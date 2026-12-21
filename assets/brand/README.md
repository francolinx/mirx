# Mirx logo kit

The logo is a silver octagon mirror with a face drawn by hand in it. The frame is polished and the face is not, on
purpose: the mirror shows whoever is using it.

Everything in this folder is written by `make_brand.py` from one drawing (`assets/logo/reflection/make_logo3.py`).
No file here is edited by hand: change the drawing, run the script, and every format follows.

## Which file

| For | Use |
| --- | --- |
| A web page, a slide, anything that shows SVG | `svg/mirx-mark.svg` |
| Next to the name (site header, README, footer) | `svg/mirx-logo-horizontal.svg`; `-on-dark` on a dark background |
| A square space (cover, title slide) | `svg/mirx-logo-stacked.svg`; `-on-dark` on a dark background |
| 16 to 24 px (browser tab, tray, small buttons) | `svg/mirx-mark-small.svg`, a plainer cut with a bolder face |
| A picture where SVG is not accepted | `png/mirx-mark-<size>.png`, clear background, 16 to 1024 px |
| Printing | `print/*.pdf`, vector, good at any size |
| Printing from a picture | `python3 assets/brand/make_brand.py --big` writes 2048 and 4096 px pictures into `print/` |
| One ink only (stamp, engraving, a dark shirt) | `svg/mirx-mark-black.svg`, `svg/mirx-mark-white.svg` |
| Printing that cannot blend colors (vinyl, embroidery) | `svg/mirx-mark-flat.svg`, four flat colors |
| A web site | all of `web/`: the files at the site's root, the lines of `web/head.html` in `<head>` |
| Link previews | `web/og-image.png` (1200 x 630) |
| The repository's social picture | `web/social-preview-1280x640.png` |
| Profile pictures | `web/avatar-800.png`, safe inside a circle |
| Windows, macOS, an app store | `app/mirx.ico`, `app/mirx.icns`, `app/app-icon-1024.png` |
| An app icon with rounded corners | `svg/mirx-icon-dark.svg`, `svg/mirx-icon-light.svg`, and their pictures in `png/` |

## Colors

| Name | Value |
| --- | --- |
| Ink: the face, the name on light | `#121a36` |
| Paper: the name on dark | `#f1f5f9` |
| Night: dark backgrounds, the site's theme color | `#0d1017` |
| Silver frame | `#ffffff` to `#7c8aa1`; flat `#b3bdcc` |
| Glass | `#e9f0fd` to `#899ed8`; flat `#d6e1f8` |

## Rules of thumb

- Leave clear space around the mark, at least a quarter of its width.
- Under 32 px use the small cut. The notches and the streaks of light turn to noise there.
- Do not redraw the face straighter or more even. Its unevenness is the point.
- Do not stretch, tilt or recolor the mark. On a busy picture, put it on the dark or the light square.
- The wordmark is written MirX: the X stands as tall as the M, and its four ends are shaded the way the mirror's
  four notches are (the frame's silver on light backgrounds, the blue of the glass on dark ones). In running text
  the name is still Mirx.
- The name is set in Inter SemiBold (SIL Open Font License). In these files the letters are outlines, so no font is
  needed to show them.
- The files are RGB. A print shop that needs CMYK can convert from the PDFs.
