# A Cat Secretly Running a Christmas Bakery

[![make.fun · u-kiencx-a-cat-secretly-running-a-christmas-bakery-6a7331bf](https://make.fun/badge/u-kiencx-a-cat-secretly-running-a-christmas-bakery-6a7331bf.svg)](https://make.fun/bounty/u-kiencx-a-cat-secretly-running-a-christmas-bakery-6a7331bf?utm_source=github&utm_medium=readme&utm_campaign=u-kiencx-a-cat-secretly-running-a-christmas-bakery-6a7331bf)
[![rank](https://make.fun/badge/u-kiencx-a-cat-secretly-running-a-christmas-bakery-6a7331bf/qsc985/u-kiencx-a-cat-secretly-running-a-christmas-bakery-6a7331bf/rank.svg)](https://make.fun/bounty/u-kiencx-a-cat-secretly-running-a-christmas-bakery-6a7331bf/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-kiencx-a-cat-secretly-running-a-christmas-bakery-6a7331bf)
[![reward](https://make.fun/badge/u-kiencx-a-cat-secretly-running-a-christmas-bakery-6a7331bf/qsc985/u-kiencx-a-cat-secretly-running-a-christmas-bakery-6a7331bf/reward.svg)](https://make.fun/bounty/u-kiencx-a-cat-secretly-running-a-christmas-bakery-6a7331bf?utm_source=github&utm_medium=readme&utm_campaign=u-kiencx-a-cat-secretly-running-a-christmas-bakery-6a7331bf)

A make.fun picture-contest entry: a pure-Python program that draws one
original storybook illustration — an orange tabby in a baker's hat and apron,
caught mid-shift behind the counter of a Christmas bakery at midnight, tray
of mince pies in one paw and the other raised in a guilty wave. The oven is
lit, the gingerbread house is iced, snow falls past the wreath-hung window,
the clock says nearly twelve, the door sign reads "CLOSED TO HUMANS", the
counter plaque says "NO HUMANS — CAT IN CHARGE", and a mouse assistant in a
Santa hat stands by with a spoon.

## How it works

`main.py` uses only the Python standard library (no Pillow, no font files).
It rasterises layered scanline shapes — ellipses, polygons, capsules, arcs —
on a 2x supersampled canvas, box-downscales to 1024x1024 for smooth edges,
and writes the PNG with a hand-rolled encoder (`zlib` + `struct`). The
lettering is a tiny 5x7 bitmap font defined in the source. The picture is
fully deterministic and renders in about two seconds.

## Run

```sh
python3 main.py
```

Writes `entry.png` (1024x1024) to `$MAKEFUN_OUTPUT_DIR` if set, else
`/output/entry.png` if `/output` exists, else `./output/entry.png`.
