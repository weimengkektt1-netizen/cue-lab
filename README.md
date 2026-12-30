# 球路实验室 · Cue Lab

在手机或电脑上对比直线定杆、30° 切球和碰库加塞。网页内置用 Pooltool 1.0.1 提前计算的 535 组球路，可以切换球杆视角和俯视视角，调整杆速和打点，逐帧查看撞击附近的走位。

## 试打

打开 `docs/index.html`，选择「直线定杆」。保持默认的 70 cm 碰球前距离和偏下 0.22 R 打点，依次点选三档杆速，观察白球碰撞后的位移。

| 杆速 | 白球碰撞后的净位移 |
| --- | --- |
| 1.50 m/s | 前进约 25.2 cm |
| 2.00 m/s | 前进约 0.7 mm |
| 2.50 m/s | 回拉约 6.4 cm |

R 是球半径。以上数据来自水平出杆的标准模型，实际球台的台呢、库边和球况会影响走位。

## GitHub Pages

在仓库的 Settings → Pages 选择 Deploy from a branch，选中 `main` 分支和 `/docs` 目录，保存后等待部署完成。网站只使用该目录下的静态文件。详情见 [GitHub Pages 文档](https://docs.github.com/en/pages/getting-started-with-github-pages/configuring-a-publishing-source-for-your-github-pages-site)。

## 重新计算球路

`tools/cue_lab.py` 用于本地物理模拟。仅查看网页时无需安装 Python。若要重新计算，建议在 Python 3.12 虚拟环境中按照脚本开头的说明安装依赖。首次运行需要等待即时编译。

```sh
python tools/cue_lab.py
python tools/cue_lab.py --mode line --distance .70 --tip -.22 --speed 2.0 --out shot.json
python tools/cue_lab.py --grid results.json
```

第二条命令导出单杆轨迹，第三条命令生成全部预设。更新网页数据时，用新生成的 JSON 替换 `docs/index.html` 中 ID 为 `experiments` 的数据块内容。若改变参数档位，也需要调整页面控件。详见 [Pooltool 文档](https://pooltool.readthedocs.io/en/stable/)。

本版本提供固定场景的离线回放，尚未接入任意摆球、实时物理计算或联网对战。
