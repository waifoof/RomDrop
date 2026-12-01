<p align="center"><img src="icon.png" width="128" alt="RomDrop"></p>

# RomDrop

I got sick of downloading stuff on my PC, unzipping it, figuring out which folder it goes in and then copying it over to my Batocera box. So I made this.

RomDrop runs on your Batocera machine and gives you a little web page on your home network. Paste a link in from your phone, and the box downloads it itself, works out what system it's for, unzips it and puts it where it belongs. The game list refreshes on its own, so it's just there when you pick up the controller.

## What it does

- Cartridge games go straight into the right folder. If you've got a pack of zips inside a zip, it unpacks that too.
- Disc games (cue/bin, gdi, iso) get converted to CHD so they take up less space. Multi-disc games end up as one entry with an .m3u, even if every disc was a separate link or you add the last disc a week later.
- Arcade and Neo Geo zips are left alone, because unzipping those breaks them.
- It guesses the system from the file type, from a `platform=` bit in the link, or from names like "PS1", "Saturn" or "Mega Drive". If it can't tell (PS1 vs Saturn cue/bin files look identical), it parks the file in `romdrop/unsorted`. Just drag it into `romdrop/drop/<system>` and it gets filed - no need to find the link again.
- Slow or flaky downloads get retried and pick up where they left off. Stuff you already have gets skipped.
- There's also a drop folder on the network share. Copy files into `romdrop/drop` from your PC and they get sorted the same way.
  If you want to pick the system yourself, put them in `romdrop/drop/<system>` instead (e.g. `romdrop/drop/pcfx`).
- You can stick it on your phone's home screen and it behaves like an app.

Please only use it for files you're actually allowed to download, like your own backups, homebrew, or patches for games you own. RomDrop doesn't come with or link to any games.

## Installing

You need Batocera v40 or newer. SSH into the box (user `root`, password `linux` unless you've changed it) and run:

```sh
curl -fsSL https://raw.githubusercontent.com/waifoof/RomDrop/main/install.sh | bash
```

When it finishes it tells you the address to open, something like `http://192.168.1.70:8088`. It starts itself every time the box boots.

**Putting it on your phone**
- iPhone: open the address in Safari, tap Share, then Add to Home Screen
- Android: open it in Chrome, tap the ⋮ menu, then Add to Home screen

## Settings

You don't have to change anything, but if you want to, make a file at `/userdata/system/romdrop/romdrop.conf` with any of these and then reboot (or run `batocera-services restart romdrop`):

```sh
ROMDROP_PIN=1234        # asks for a PIN before it'll take a link
ROMDROP_PORT=8088       # which port the page is on
ROMDROP_ROMS=/userdata/roms
ROMDROP_BASE=/userdata/romdrop
```

## Things to know

- Links have to be direct downloads, meaning the link itself is the file. Google Drive or Mega share pages won't work because they give you a web page, not the file.
- `.zip` always works. `.7z` and `.rar` need a 7-Zip tool on the box (`7z`, `7za` or `7zr`).
- The page only works on your home network, it's not reachable from the internet. If you share your Wi-Fi with people you don't trust, set a PIN.
- New games come in without box art, so scrape them like normal.
- If something goes wrong, the log is at `/userdata/system/logs/romdrop.log`.

## Removing it

```sh
batocera-services disable romdrop; batocera-services stop romdrop
rm -rf /userdata/system/romdrop /userdata/system/services/romdrop
```

## Licence

MIT, do what you want with it.
