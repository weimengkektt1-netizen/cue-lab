"""独立台球实验 / an offline billiards physics experiment.

Python 3.12, pooltool-billiards 1.0.1, default 3D resolver.
Linux or Windows in a fresh virtual environment
    python -m pip install pooltool-billiards==1.0.1 --extra-index-url https://archive.panda3d.org/
macOS in a fresh virtual environment
    python -m pip install pooltool-billiards==1.0.1

Run the three straight shots
    python cue_lab.py
Change a shot, export its trajectory at 120 Hz, or generate the viewer data
    python cue_lab.py --mode line --distance .7 --tip -.22 --speed 2.0 --out shot.json
    python cue_lab.py --mode cut --tip -.3 --speed 2.3 --out cut.json
    python cue_lab.py --mode rail --tip .36 --speed 2 --out rail.json
    python cue_lab.py --grid results.json

All layouts are original. No services, assets or calibration data of another
application are used. The first simulation may need time for JIT compilation.
"""
import argparse
import json
from math import atan2, cos, degrees, radians, sin, sqrt
from pathlib import Path

import numpy as np
import pooltool as pt

LENGTH, WIDTH, R = 2.54, 1.27, 0.028575
TABLE = pt.Table.from_table_specs(pt.objects.PocketTableSpecs(l=LENGTH, w=WIDTH))
AIM = np.array([1.0, 2.0]) / sqrt(5)
OBJECT = np.array([.87, 1.74])
SPEEDS = [1.5, 1.75, 2., 2.25, 2.5]
DISTANCES = [.35, .70, 1.05]
HEIGHTS = [-.46, -.40, -.36, -.30, -.27, -.24, -.22, -.20, -.18, -.15, -.12, -.08, 0, .12, .24, .36]
SIDES = [.45, .36, .27, .18, .09, 0, -.09, -.18, -.27, -.36, -.45]


def simulate(mode, speed, tip, distance):
    """Speed in m/s is cue-stick speed, distance in m is the free approach.
    For line and cut, tip is vertical b/R (positive up). For rail it is
    the side parameter a (positive left). All shots use a level cue.
    """
    if not (0.5 <= speed <= 5 and -.5 <= tip <= .5 and .1 <= distance <= 1.35):
        raise ValueError("Use 0.5–5 m/s, tip from -0.5 to 0.5, distance 0.1–1.35 m")
    if mode == "rail":
        start, phi, a, b = (.47, .62), 52., tip, 0.
        others = []
    else:
        contact = OBJECT - 2 * R * AIM
        phi = degrees(atan2(AIM[1], AIM[0])) + (30 if mode == "cut" else 0)
        start = contact - distance * np.array([cos(radians(phi)), sin(radians(phi))])
        a, b = 0., tip
        others = [pt.Ball.create("1", xy=OBJECT)]
    shot = pt.System(table=TABLE.copy(), cue=pt.Cue(cue_ball_id="cue"),
                     balls=[pt.Ball.create("cue", xy=start), *others])
    shot.cue.set_state(V0=speed, phi=phi, a=a, b=b, theta=0.)
    pt.simulate(shot, inplace=True)
    return shot


def record(shot, mode):
    """Store rigid-body states only at event boundaries, in SI units.
    For the viewer, long side is x, short side is y (positive downward).
    [time, x, y, vx, vy, state, z, vz, angular x, angular y, angular z].
    Each segment of free motion has constant linear acceleration. The viewer
    uses its two endpoint positions and initial velocity to interpolate.
    """
    pockets = {e.ids[0]: e for e in shot.events if e.event_type == pt.EventType.BALL_POCKET}
    walls = [e for e in shot.events if e.event_type in
             (pt.EventType.BALL_LINEAR_CUSHION, pt.EventType.BALL_CIRCULAR_CUSHION)
             and "cue" in e.ids]
    hits = walls if mode == 'rail' else [e for e in shot.events
                                         if e.event_type == pt.EventType.BALL_BALL]
    tracks = []
    for name in ('cue', '1'):
        if name not in shot.balls:
            continue
        points = []
        for h in shot.balls[name].history:
            # Use the approach position when a ball is sunk, not the location
            # at the bottom of the pocket to which the solver then moves it.
            state = pockets[name].get_ball(name).state if h.s == 4 else h
            p, v, w = state.rvw
            row = [round(float(x), 7) for x in (
                h.t, p[1], WIDTH-p[0], v[1], -v[0], h.s, p[2], v[2], w[1], -w[0], w[2])]
            row[5] = int(row[5])
            if points and points[-1][0] == row[0]:
                points.pop()
            points.append(row)
            if h.s == 4:
                break
        tracks.append(points)
    result = dict(tracks=tracks, time=round(shot.t, 7),
                  pocket=list(pockets), banks=len(walls), hit=None)
    if not hits:
        return result
    event = hits[0]
    incoming = event.get_ball("cue").state.rvw
    v = event.get_ball("cue", initial=False).state.rvw[1, :2]
    result["hit"] = round(event.time, 7)
    result["speed"] = round(float(np.linalg.norm(incoming[1, :2])), 5)
    if mode == "line":
        if "cue" not in pockets:
            delta = shot.balls["cue"].state.rvw[0, :2] - incoming[0, :2]
            result["mm"] = round(float(delta @ AIM * 1000), 4)
    elif mode == "cut":
        obj = event.get_ball("1", initial=False).state.rvw[1, :2]
        ratio = (v @ obj) / max(1e-12, np.linalg.norm(v) * np.linalg.norm(obj))
        result["angle"] = round(degrees(np.arccos(np.clip(ratio, -1, 1))), 3)
    else:
        # The initial rail contact is against the long cushion, normal to X.
        result["angle"] = round(degrees(atan2(abs(v[1]), abs(v[0]))), 3)
    return result


def make_grid():
    samples = {}
    for mode in ("line", "cut", "rail"):
        for i, d in enumerate([.70] if mode == "rail" else DISTANCES):
            for j, v in enumerate(SPEEDS):
                for k, h in enumerate(SIDES if mode == "rail" else HEIGHTS):
                    samples[f"{mode}-{i}-{j}-{k}"] = record(simulate(mode, v, h, d), mode)
    return dict(speeds=SPEEDS, distances=DISTANCES, heights=HEIGHTS, sides=SIDES, samples=samples)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("line", "cut", "rail"), default="line")
    parser.add_argument("--speed", type=float, help="Cue-stick speed in m/s")
    parser.add_argument("--distance", type=float, default=.70, help="Free path in m for line/cut")
    parser.add_argument("--tip", type=float, default=None, help="Up + / down -, or left + / right - for rail")
    parser.add_argument("--out", type=Path, help="Output JSON for one shot at 120 Hz")
    parser.add_argument("--grid", type=Path, help="Output the browser viewer's event data as JSON")
    args = parser.parse_args()
    if args.grid:
        data = make_grid()
        args.grid.write_text(json.dumps(data, allow_nan=False, separators=(',', ':')), encoding="utf-8")
        print("Shots", len(data["samples"]))
        return
    speeds = [args.speed] if args.speed is not None else ([2.] if args.out else [1.5, 2., 2.5])
    h = args.tip if args.tip is not None else (.36 if args.mode == 'rail' else -.22)
    for v in speeds:
        shot = simulate(args.mode, v, h, args.distance)
        data = record(shot, args.mode)
        print("Cue speed", v, "m/s", {k: val for k, val in data.items() if k != 'tracks'})
        if args.out:
            pt.continuize(shot, dt=1/120, inplace=True)
            data["input"] = dict(mode=args.mode, speed=v, tip=h,
                                  distance=None if args.mode=='rail' else args.distance)
            data["samples_120Hz"] = {name: [dict(t=float(x.t), position=x.rvw[0].tolist(),
                velocity=x.rvw[1].tolist(), angular_velocity=x.rvw[2].tolist(), state=int(x.s))
                for x in b.history_cts] for name, b in shot.balls.items()}
            data["axis_note"] = "samples_120Hz uses pooltool coordinates in metres. tracks uses viewer axes."
            args.out.write_text(json.dumps(data, allow_nan=False), encoding='utf-8')


if __name__ == "__main__":
    main()
