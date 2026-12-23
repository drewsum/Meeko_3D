# Meeko

![Meeko, a black and white cat with green eyes, sitting on a patterned rug and looking at the camera](docs/meeko.jpg)

Play as Meeko, a small black and white cat with green eyes, in a sunlit living room. The game runs in your browser.

## Play it on Windows

You don't need to know Docker or have it installed yet. Setup is a one-time job; after that it's a double-click.

You need Windows 11 (23H2 or newer) or Windows 10 (22H2), 64-bit, with 8 GB of memory.

### 1. Install Git

Open the Start menu, type **PowerShell**, open it, and run:

```powershell
winget install --id Git.Git -e
```

Or download it from [git-scm.com](https://git-scm.com/download/win) and accept the default options. Close PowerShell when it finishes, so the next window can find Git.

### 2. Install Docker Desktop

1. Download it from [docker.com](https://www.docker.com/products/docker-desktop/). Most PCs need the **AMD64** version, including ones with an Intel processor.
2. Run the installer. If it offers **Use WSL 2 instead of Hyper-V**, keep that ticked.
3. Restart the PC if it asks you to.
4. Open **Docker Desktop** from the Start menu and accept the terms. If it asks you to sign in, you can skip that.
5. Wait until the bottom left corner says the engine is running.

### 3. Clone this repo

Open a new PowerShell window and run:

```powershell
cd $HOME\Documents
git clone https://github.com/drewsum/Meeko_3D.git
```

### 4. Build and play

Open the `Documents\Meeko_3D` folder and double-click **start.bat**.

It starts Docker Desktop if needed, builds the container, waits until the game is ready, and opens it in your browser. The first build downloads a small web server, so it takes a little longer than later ones.

The address is <http://localhost:8097> if you want to bookmark it.

### Stopping, starting and updating

- **Stop:** in Docker Desktop, open **Containers** and press the stop button next to **meeko_3d**.
- **Play again:** double-click `start.bat`. If you don't stop it, Meeko also comes back whenever Docker Desktop starts, and the address above works.
- **Update:** run `git pull` in the `Meeko_3D` folder, then double-click `start.bat`.
- **Remove:** delete **meeko_3d** under **Containers** and **meeko3d** under **Images**, then delete the folder.

### Build it by hand instead

Open the terminal in Docker Desktop (the **Terminal** button at the bottom right) and run:

```powershell
cd $HOME\Documents\Meeko_3D
docker compose up -d --build
```

A container can't open a window on your PC, so this way the browser doesn't open by itself. Go to **Containers**, expand **meeko_3d**, and click the **8097:80** link. `start.bat` does that last step for you.

### If something goes wrong

| What you see | What to do |
|---|---|
| "Docker Desktop is not installed" | Do step 2, then run `start.bat` again |
| Docker says virtualization is off | Turn on Intel VT-x or AMD SVM in your PC's BIOS settings, then restart |
| Docker says WSL needs an update | Run `wsl --update` in PowerShell, then restart Docker Desktop |
| "Port is already allocated" | Make a file named `.env` in the folder containing `MEEKO_PORT=8123`, then run `start.bat` again |
| `git` is not recognized | Close PowerShell and open a new window |
| The game is slow or stays black | Update your graphics driver, and check that hardware acceleration is on in your browser's settings |

## Controls

| Key | What Meeko does |
|---|---|
| W A S D, or arrows | Walk, relative to the camera |
| Shift | Run |
| Mouse, wheel | Orbit the camera, zoom |
| Space | Jump to the ring, or hop if there isn't one |
| E | Meow |
| F | Bat, scratch, eat or drink, whichever is in front |
| C | Sit, then loaf, then lie down |
| M, H | Mute, hide the hints |
| V | Switch between captured mouse and drag-to-look (use this over Remote Desktop) |

On a phone or tablet, the left thumb walks, the right thumb looks, and buttons do the rest. Look speed is under **Options**; press Esc first to free the mouse.

Meeko steps over low things but won't walk off a ledge; use Space to come down. From the sideboard, the shelves climb to the bookcase and the tall cat tree.

## For developers

**On a server:** `docker compose up -d --build`, or in Portainer add a stack from this repository with `docker-compose.yml` as the compose path. Set `MEEKO_PORT` to change the port. There is no login.

**Without Docker:** `python serve.py --open` (Python 3.8 or newer, nothing to install).

**Rebuild the cat or the room:** `pip install numpy scipy scikit-image opencv-python-headless`

| Command | What it makes |
|---|---|
| `python pipeline/cat_model.py` | Meeko: `web/assets/meeko.bin` and `.json` |
| `python pipeline/textures.py` | Floor, rug, fabric and other textures |
| `python pipeline/room.py` | The room, its collision boxes and light map layout |
| `blender -b -P pipeline/bake.py` | Baked light (Blender 5.2, with `MEEKO_SPP=1200` for the shipped quality) |
| `python pipeline/lightmap.py` | Packs the bake into `web/assets/lightmap.webp` |

After changing `room.py`, run the last three in order, because the baked light only fits the layout it was made for. To move furniture, change the positions in the `settle(...)` calls.

Meeko's markings are drawn in `pipeline/cat_model.py` (`FACE`, `head_col`, `body_col`), and overall size is `SIZE` in `web/cat.js`.
