# LEGO Mosaic Generator

A desktop application that turns any photo into a buildable LEGO® mosaic, with a printable step-by-step assembly guide.

| Original | Mosaic |
|:---:|:---:|
| <img src="docs/images/original.jpg" alt="Girl with a Pearl Earring, original painting" height="420"> | <img src="docs/images/mosaic.png" alt="The same painting rebuilt with brick colours and shapes" height="420"> |

*Girl with a Pearl Earring, Johannes Vermeer (public domain). CIELAB matching, 12,255 pieces.*

## How it works

1. **Resize**: the photo is reduced with Lanczos resampling; each remaining pixel becomes one stud.
2. **Match colours**: every pixel takes the closest colour in the brick catalogue, by RGB distance or by perceptual distance in CIELAB space.
3. **Place bricks**: a greedy algorithm fills the grid with real brick shapes, trying larger pieces in both orientations before falling back to 1x1.
4. **Export**: the app saves the mosaic image and a PDF guide with the pieces needed on each page.

<img src="docs/images/assembly_guide.png" alt="A page of the PDF assembly guide" width="700">

For more examples and the design choices, see the [project presentation](docs/presentation.pdf).

## Getting started

You need Python 3 with Tkinter (included on Windows and macOS; on Debian/Ubuntu run `sudo apt install python3-tk`).

```bash
pip install -r requirements.txt
python main.py
```

Choose an image, set the scale (start with 0.05) and generate the mosaic. The brick catalogue is included in `data/`. The interface is in Italian.

Only open `.lmosaic` project files that you created yourself: they use Python's pickle format, which can run code when loaded.

## Project structure

| Folder | Role |
|---|---|
| `models/` | Data classes for colours, mosaics and statistics |
| `services/` | Image processing, brick placement, catalogue, PDF export |
| `controllers/` | Runs the pipeline and notifies the view through callbacks |
| `views/` | Tkinter interface |
| `tests/` | Unit tests |

The services do not depend on the interface and are injected in `main.py`, so they can be tested on their own.

## Tests

```bash
python -m unittest discover tests
```

GitHub Actions runs the same tests at every push.

## Possible improvements

- Floyd–Steinberg dithering for smoother gradients
- Shopping list with a cost estimate
- Crop and colour tools in the interface

## Licence

Released under the [GNU GPL v3](LICENSE).

LEGO® is a trademark of the LEGO Group, which does not sponsor, authorise or endorse this project.
