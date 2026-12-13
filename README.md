<p align="center"><img src="icon.png" width="128" alt="RomDrop"></p>

# RomDrop

Okay so basically I got sick of downloading stuff on my pc, unzipping it, working out what folder it goes in and then copying it over to my Batocera box every time. So I made this.

It runs on the Batocera box itself and gives you a little page on your home wifi. You paste a link in from your phone and the box downloads it, works out what system it's for, unzips it and chucks it in the right folder. The game list refreshes by itself so it's just there when you pick up the controller.

## What it does

- Cart games just go straight in. If it's a zip full of zips it unpacks that too.
- Disc games (cue/bin, gdi, iso) get turned into CHD so they're smaller. Multi disc games end up as one entry with an m3u, even if every disc was its own link or you grab the last disc a week later.
- Arcade and Neo Geo zips get left alone cause unzipping those breaks them.
- It works out the system from the file type, the `platform=` bit in the link if there is one, or names like PS1, Saturn, Mega Drive etc. If it can't tell (PS1 and Saturn cue/bins look the same) it chucks it in `romdrop/unsorted`. Just drag it into `romdrop/drop/<system>` and it'll sort it, no need to find the link again.
- If a download is slow or drops out it retries and picks up where it left off.
- If you've already got the game it'll ask you first, even if it's named a bit different like (U) [!] vs (USA). Just hit Add anyway or Skip. Translations and hacks don't count as the same game.
- Got the file on your phone already? Hit Choose Files on the page and upload it straight to the box. You can do a few at once.
- There's a drop folder on the share too. Copy stuff into `romdrop/drop` from your pc and it gets sorted the same way. Want to pick the system yourself? Use `romdrop/drop/<system>` instead, like `romdrop/drop/pcfx`.
- You can put it on your phone's home screen and it works like an app.
- There's a Terminal on the page too. It runs commands on the box like ssh does (as root), so you can tweak configs from your phone without a pc. `cd` sticks between commands and up/down goes through your history. Each command gets 2 minutes, so for long stuff end it with `>/dev/null 2>&1 &`. It uses the same pin as everything else, so set one if other people use your wifi, or turn it off with `ROMDROP_TERMINAL=0`.
- There's a Remote bit at the bottom too. Touchpad for the mouse (drag to move, tap to click, two fingers to scroll), Esc/Enter/arrows, a box to type stuff, and buttons to refresh the games, restart the menu or reboot. Handy for wine popups and stuff when you've got no keyboard.

Only use it for stuff you're actually allowed to download. Your own backups, homebrew, patches for games you own, that kind of thing. It doesn't come with any games and doesn't link to any.

## Installing

You need Batocera v40 or newer. SSH into the box (it's `root` and the password's `linux` unless you changed it) and run this:

```sh
curl -fsSL https://raw.githubusercontent.com/waifoof/RomDrop/main/install.sh | bash
```

When it's done it'll tell you the address, something like `http://192.168.1.70:8088`. It starts up by itself every time the box boots so you don't have to do anything else.

**Getting it on your phone**
- iPhone: open the address in Safari, hit Share, then Add to Home Screen
- Android: open it in Chrome, hit the ⋮ menu, then Add to Home screen

## Settings

You don't need to touch anything. But if you want to, make a file at `/userdata/system/romdrop/romdrop.conf` with whatever you want from this and reboot (or run `batocera-services restart romdrop`):

```sh
ROMDROP_PIN=1234        # makes it ask for a pin before it takes a link or does anything with the remote or terminal
ROMDROP_TERMINAL=0      # turns the terminal off
ROMDROP_PORT=8088       # what port the page is on
ROMDROP_ROMS=/userdata/roms
ROMDROP_BASE=/userdata/romdrop
```

## Stuff to know

- Links have to be direct downloads, so the link has to actually be the file. Google Drive or Mega share pages won't work cause they give you a web page not the file.
- Some sites give you links that expire after a few hours, so if one fails just grab a fresh link.
- `.zip` always works. `.7z` and `.rar` need a 7zip tool on the box (`7z`, `7za` or `7zr`).
- The page only works on your home wifi, it's not on the internet. If you've got people on your wifi you don't trust just set a pin.
- New games come in with no box art so just scrape them like normal.
- If something goes wrong the log's at `/userdata/system/logs/romdrop.log`.

## Updating

Run the install line again (over ssh, or in RomDrop's own Terminal once you've got a version that has one). It keeps your settings.

## Getting rid of it

```sh
batocera-services disable romdrop; batocera-services stop romdrop
rm -rf /userdata/system/romdrop /userdata/system/services/romdrop
```

## Support

If RomDrop saves you some hassle and you feel like it, you can [shout me a coffee on Ko-fi](https://ko-fi.com/waifoof). Totally optional, it's free either way.

## Licence

MIT. Do whatever you want with it.
