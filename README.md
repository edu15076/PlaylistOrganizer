# PlaylistOrganizer

Classifies your music by **artist and album** or by **genre and subgenre**, and writes the
result as playlists in TIDAL or Spotify, or as folders on your computer.

The place where the music is read and the place where the result is written are
independent. For example, the genres you keep in your local files can organize your TIDAL
playlists. Everything can also be kept in a [text file](#organization-file) that you edit and take
from one service to another.

* [What you can do](#what-you-can-do)
* [Installation](#installation)
* [First run](#first-run)
* [Your computer](#your-computer)
* [TIDAL](#tidal)
* [Spotify](#spotify)
* [Organization file](#organization-file)
* [Command reference](#command-reference)
* [Settings](#settings)
* [How playlists are controlled](#how-playlists-are-controlled)
* [Troubleshooting](#troubleshooting)
* [Development](#development)
* [License](#license)

## What you can do

| I want to | Command | More |
|-----------|---------|------|
| Organize TIDAL with the genres of my computer | `python -m playlist_organizer --target tidal` | [TIDAL](#tidal) |
| The same in Spotify | `python -m playlist_organizer --target spotify` | [Spotify](#spotify) |
| Organize my files in folders | `python -m playlist_organizer --target local --output D:/MusicOrganized` | [Your computer](#your-computer) |
| Take playlists from one service to another | `python -m playlist_organizer --source tidal --target spotify --index playlist` | [Organization file](#organization-file) |
| Save my library in a text file | `python -m playlist_organizer --target file --file library.yaml` | [Organization file](#organization-file) |
| Use a file that I edited | `python -m playlist_organizer --source file --file library.yaml --target tidal` | [Organization file](#organization-file) |
| Listen to new albums before classifying them | `python -m tidal.albums new` | [New albums](#new-albums) |
| Know the TIDAL folder of each playlist | `python -m tidal.folders` | [Folders](#folders) |

None of these commands writes anything: they only show the result. Add `--apply` to the ones that
write, which are all but the last.

## Installation

You need Python 3.12 or newer. The commands below are for PowerShell, run from the
project folder:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```

Fill in `.env`, not `.env.example`: the first is ignored by git, the second is not. You
only need the values of the services you use, that are in [Settings](#settings).

If PowerShell refuses to run `Activate.ps1`, skip that line and write `.venv\Scripts\python` instead
of `python` in every command.

To check that everything is installed, see the options:

```powershell
python -m playlist_organizer --help
```

## First run

**Nothing is written unless you add `--apply`.** Without it, the program only shows what it
would do, so start there:

```powershell
python -m playlist_organizer --target local --output D:/MusicOrganized --only "Metal/Metalcore*"
```

It needs `MUSIC_LIBRARY` in `.env` and the genres of [MusicBee](#your-computer), but no account. Each
line of the result is a folder, or a playlist when the target is a service:

```
    link  Genres/Metal/Metalcore  (+27)
    link  Genres/Metal/Metalcore/Deathcore  (+12)
    link  Genres/Metal/Metalcore/Deathcore/Symphonic Deathcore  (+10)
    link  Genres/Metal/Metalcore/Melodic Metalcore  (+21)

4 groups, nothing was written (use --apply to write)
```

| Part                       | Meaning                                                        |
|----------------------------|----------------------------------------------------------------|
| `create`                   | The playlist doesn't exist and is created                      |
| `override`                 | The playlist exists and its tracks are replaced                |
| `update`                   | The playlist exists and only receives the tracks it lacks      |
| `keep`                     | Nothing is changed                                             |
| `link`, `copy`             | Files are created on the computer                              |
| `(+27)`                    | Tracks that are added                                          |
| `[3 missing]`              | Tracks that weren't found in the target, listed at the end     |
| `!`                        | A warning about the line above it                              |

An `override` also **removes** the tracks that are no longer in the group, and that number
isn't shown.

When the result looks right, run the same command with `--apply`. A whole library can
create hundreds of playlists, so use `--only` to begin with a few of them.

## The classifications

| `--index` | As playlists                                   | As folders                                       |
|-----------|------------------------------------------------|--------------------------------------------------|
| `folder`  | `Artist`<br>`Artist/(Year) Album`              | `Artists/Artist/(Year) Album/`                   |
| `genre`   | `Genre`<br>`Genre/Subgenre`<br>`Genre/Subgenre (Pure)` | `Genres/Genre/Subgenre/Artist/(Year) Album/` |
| `all`     | `All in One Place`, with every track           | `Playlists/All in One Place/Artist/(Year) Album/` |

* `folder` and `genre` are used when `--index` isn't given. To also have all the tracks together,
  use `--index folder genre all`.
* Folders go as deep as your tags do, and a file is only placed in the deepest ones.
  Playlist names have only the main genre and the subgenre, as in `Metal/Deathcore`, and a
  parent playlist has all the tracks of its subgenres.
* A playlist made by this app is renamed when only the case, the punctuation or the ` *` of
  its name changed.
* A track with many genres is in all of them. `(Pure)` playlists have only the tracks with
  no other genre, and exist only when that makes a difference. Set `PURE_GENRES=False` in
  `.env` to not create them.
* An album that only has a playlist with another year or edition, such as a remaster, isn't
  created again. It appears as `keep`, with the name of the one that exists.
* A playlist name ending in ` *` is an album that isn't complete.
* An updated playlist stays in the folder where you put it. A new one is created out of any
  folder: see [Folders](#folders) for TIDAL.

## Your computer

Set the folder of your music in `.env`:

```
MUSIC_LIBRARY=D:/Music
```

FLAC, M4A, MP3, OGG and Opus files are read. These tags are used: `title`, `artist`,
`albumartist`, `album`, `date`, `discnumber`, `tracknumber`, `tracktotal`, `genre` and
`isrc`.

**MusicBee is needed for the genres.** A file only has a list such as `Blackgaze, Black
Metal, Metal`, and the genre tree of MusicBee tells which one is inside the other. The tree
of your MusicBee installation is used by default. To use another one, set
`MUSICBEE_GENRES` to a file in this format:

```
Metal::genre
    Black Metal::genre
        Blackgaze::genre
```

### Organizing the files

```powershell
python -m playlist_organizer --target local --output D:/MusicOrganized --index genre
```

Your library is never changed and existing files are never overwritten. The organized files
are created in `--output`, which can't be inside the library, together with their `.lrc`
lyrics and `cover.jpg`.

| `--mode` | Space       | Where            | If you edit the tags of a created file            |
|----------|-------------|------------------|----------------------------------------------------|
| `link` (default) | None extra | Same drive only | The original usually changes too: it is the same file |
| `copy`   | A full copy | Any drive        | The original stays the same                        |

Files from an earlier run are not removed when a genre or an album changes.

## TIDAL

1. Create an app in the [TIDAL dashboard](https://developer.tidal.com/dashboard).
2. Add this redirect URI to it, exactly as written and with no `/` at the end:
   `http://127.0.0.1:8889/callback`
3. Enable these scopes: `playlists.read`, `playlists.write`, `collection.read`,
   `collection.write`, `search.read` and `user.read`.
4. Copy the client ID to `.env`. The client secret isn't used.

```
TIDAL_CLIENT_ID=your-client-id
TIDAL_REDIRECT_URI=http://127.0.0.1:8889/callback
```

The first command that uses TIDAL opens your browser to log in. The login is saved in
`.tidal_cache`.

```powershell
python -m playlist_organizer --source local --target tidal --index genre
```

New playlists are unlisted: they aren't public, but anyone with the link can open them. They
are created outside your TIDAL folders.

### New albums

```powershell
# 1. A playlist for each album saved in your TIDAL collection, except the ones that already
#    have one or that are in the computer
python -m tidal.albums new
python -m tidal.albums new --apply

# 2. After buying: the albums that are already in the computer, to move to the Queue
python -m tidal.albums downloaded

# 3. After classifying them in a file
python -m playlist_organizer --source file --file new.yaml --target tidal
python -m playlist_organizer --source file --file new.yaml --target tidal --apply

# 4. Where each playlist goes
python -m tidal.folders --file new.yaml
```

The file is described in [Organization file](#organization-file).

### Folders

The TIDAL API refuses folders and the site blocks automated browsers, so new playlists are
moved by hand. This shows the ones that are out of any folder, where each one goes and its
link:

```powershell
python -m tidal.folders
```

In the site, right-click the playlist and choose the option to move it to a folder.

The `Listen Later` folder receives the albums that weren't classified yet.

| Playlist                                    | Folder                          |
|---------------------------------------------|---------------------------------|
| `Rock`, `Metal` and their subgenres         | `Rock/Genres`                   |
| Another genre and its subgenres             | The genre, as in `Electronic`   |
| Artist or album with any rock or metal      | `Rock/Albums`                   |
| Artist or album without them                | Its first genre                 |

Only what this app made is shown.

## Spotify

The Spotify API **requires an active Premium subscription** in the account that owns the
app.

1. Create an app in the [Spotify dashboard](https://developer.spotify.com/dashboard).
2. Add the redirect URI `http://127.0.0.1:8888/callback` to it.
3. Copy the client ID and the client secret to `.env`.

```
SPOTIFY_CLIENT_ID=your-client-id
SPOTIFY_CLIENT_SECRET=your-client-secret
SPOTIFY_REDIRECT_URI=http://127.0.0.1:8888/callback
```

The first command opens your browser to log in, and the login is saved in `.cache`.

```powershell
python -m playlist_organizer --source local --target spotify --index folder
```

The Spotify API has no access to folders, so the `/` in the playlist names takes their
place.

## Organization file

A YAML file with your tracks, your playlists and how they are organized. You can edit it, keep
it as a copy, or take it to another service.

```powershell
# Export: your library, or your playlists as they are
python -m playlist_organizer --target file --file library.yaml --apply
python -m playlist_organizer --source tidal --target file --file playlists.yaml --index playlist --apply

# Import
python -m playlist_organizer --source file --file playlists.yaml --target spotify
python -m playlist_organizer --source file --file playlists.yaml --target spotify --apply
```

`--index playlist` copies the playlists with their names and order, even the ones made by hand.
Use `--only` to choose some of them, because reading all of them can take many minutes. It also
works without a file, as in `--source tidal --target spotify --index playlist`.

```yaml
version: 1
partial: true
organization:
  folders:
    Rock/Genres: { index: genre, only: [Rock, Metal] }
    Rock/Albums: { index: folder, only: [Rock, Metal] }
    Classical: { index: genre, only: [Classical] }
  names:
    album: "{artist}/({year}) {album}"
  genres:
    Metal:
      Death Metal:
        Technical Death Metal:
playlists:
  - name: Instrumental Death
    folder: Rock
    tracks:
      - USXX10000001  # Death - Flattening of Emotions
tracks:
  USXX10000001:
    title: Flattening of Emotions
    artist: Death
    album: Human
    genres: [Technical Death Metal, Death Metal, Metal]
    ids: { tidal: "123" }
missing:
  spotify: [USXX10000001]
```

| Key | Meaning |
|-----|---------|
| `partial` | `true`, the default: the groups only receive tracks, and `(Pure)` ones aren't made. `false`: the file is the whole library, so tracks that aren't in it are **removed** from the groups |
| `folders` | Where the groups of each `index` go. `only` has the main genres that are accepted. The first folder that accepts a group is used |
| `indexes` | As in `[folder, genre, all]`: these groups are made even when they fit no folder. Without it, they are left out |
| `names` | `artist`, `album`, `incomplete`, `genre`, `subgenre` and `pure`. A `/` makes a folder on the computer |
| `genres` | The genre tree. MusicBee is used for the genres that aren't in it |
| `playlists` | Playlists as they are. `folder` is optional |
| `tracks` | The key is the ISRC, or any text when there is none. `title`, `artist` and `album` are required; `album_artist`, `isrc`, `date`, `disc`, `number`, `complete`, `genres` and `ids` are optional |
| `ids` | The track in each service. They are filled in when you import with `--apply` |
| `missing` | The tracks that weren't found in each service, also filled in |

* **To correct a track** that was exchanged for another, change its `ids` and import again. To
  search for it again, delete them. A group with `partial: true` keeps the old one, that you
  have to remove by hand.
* Exporting to a file that exists adds what is new and updates the tracks of the exported
  playlists. Your comments and what you changed in the other parts are kept.
* Folders are real on the computer, and part of the name in Spotify, as in
  `Rock/Genres/Metal`. In TIDAL you move the playlists by hand: see [Folders](#folders).
* Folders aren't exported from TIDAL, because its API doesn't show them.
* A playlist that you made by hand in the target isn't changed, unless you put
  `action=update` in its description.
* The same track twice in a playlist is written once.
* The file has no audio. On the computer, it only organizes music that you already have.
* Every problem of the file is shown with its line, and nothing is written until it is fixed.

## Command reference

```powershell
python -m playlist_organizer --target {file,local,spotify,tidal} [options]
```

| Option      | Default         | Description                                                  |
|-------------|-----------------|--------------------------------------------------------------|
| `--target`  | Required        | Where the result is written                                  |
| `--source`  | `local`         | Where the tracks and their genres are read                   |
| `--index`   | `folder genre`  | `folder`, `genre`, `all` or `playlist`. A file also uses `playlist` by default |
| `--only`    | `*`             | Only the groups with this name. `*` matches any text         |
| `--apply`   | Off             | Really writes                                                |
| `--library` | `MUSIC_LIBRARY` | Computer: folder of your music                               |
| `--file`    |                 | The organization file, with `--source file` or `--target file` |
| `--output`  |                 | Computer: where the files are created, required to write there |
| `--mode`    | `link`          | Computer: `link` or `copy`                                   |

More examples:

```powershell
# Every black metal playlist, including the subgenres
python -m playlist_organizer --target tidal --index genre --only "Metal/Black Metal*"

# One artist and their albums
python -m playlist_organizer --target tidal --index folder --only "Deafheaven*"

# From one service to the other
python -m playlist_organizer --source spotify --target tidal
```

`--only` uses the playlist name. On the computer, don't include the `Artists/` or `Genres/`
that appears in the result.

## Settings

These are the values of `.env`:

| Name | Needed for | Meaning |
|------|------------|---------|
| `MUSIC_LIBRARY` | Computer | Folder of your music. `--library` replaces it |
| `MUSICBEE_GENRES` | Optional | File with the genre tree. By default, the one of your MusicBee |
| `PURE_GENRES` | Optional | `False` to not create the `(Pure)` playlists. `True` by default |
| `TIDAL_CLIENT_ID` | TIDAL | From the [TIDAL dashboard](https://developer.tidal.com/dashboard) |
| `TIDAL_REDIRECT_URI` | TIDAL | The same address as in the dashboard |
| `SPOTIFY_CLIENT_ID` | Spotify | From the [Spotify dashboard](https://developer.spotify.com/dashboard) |
| `SPOTIFY_CLIENT_SECRET` | Spotify | From the same place |
| `SPOTIFY_REDIRECT_URI` | Spotify | The same address as in the dashboard |

These ones change what is written in the description of the new playlists. The values are explained
in [How playlists are controlled](#how-playlists-are-controlled):

| Albums | Artists and genres | Default |
|--------|--------------------|---------|
| `PARSED_ALBUM_ACTION` | `PARSED_PLAYLIST_ACTION` | `override` |
| `PARSED_ALBUM_PROCESS` | `PARSED_PLAYLIST_PROCESS` | `True` |
| `PARSED_ALBUM_OVERRIDE_METADATA` | `PARSED_PLAYLIST_OVERRIDE_METADATA` | `False` |

## How playlists are controlled

The program keeps its data in the playlist description:

```
action=override process=True type=playlist tags="Metal{Black Metal{Blackgaze}}"
```

### When a playlist is the target

Playlists are found by their name, and `action` tells what can be done to them:

| `action`   | Effect                                             |
|------------|----------------------------------------------------|
| `override` | The tracks and the description are replaced        |
| `update`   | Missing tracks are added, and nothing is removed   |
| `keep`     | The playlist isn't touched                         |

**A playlist without an `action` is never touched**, which protects the ones you made by
hand. The playlists created by the program have `action=override`; change it in the
description to protect one of them.

### When a playlist is the source

Only playlists with `process=True` are read. Their tracks receive the data in the
description:

| Key                      | Effect on the tracks                                         |
|--------------------------|--------------------------------------------------------------|
| `tags`                   | Their genres, as in `tags="Metal{Black Metal,Doom Metal},Rock"` |
| `artist`, `album`, `release_date` | Replace the data of the service                     |
| `complete=True`          | The album is complete, so it has no ` *` in the name         |
| `override_metadata=True` | Ignores what the other playlists say about the same track    |

Values with spaces need quotes. When a track is in many playlists, their genres are put
together.

### How a track is found in another place

First by ISRC, the code that identifies a recording. In TIDAL and Spotify, a track that
isn't found that way is searched by name and artist, and both must match. On the computer,
only the ISRC is used.

When a track only exists there in another version, choose it in `versions.json`, with
`Artist - Album - Name` as in your library:

```json
{"tidal": {"Olivier Hecho - Guitare classique - Asturias (Leyenda)": "90008174"}}
```

## Troubleshooting

| Problem | Solution |
|---------|----------|
| `Set the ... environment variable` | The value is missing in `.env`. Check that you didn't fill in `.env.example` |
| The login page opens with an error about the client | The client ID is empty or wrong in `.env` |
| TIDAL shows error `11102` when logging in | The redirect URI in the dashboard is probably different from the one in `.env` |
| `Active premium subscription required` | The owner of the Spotify app needs Premium. After subscribing, it can take a few hours |
| `No such file or directory: ...Genres.txt` | MusicBee isn't installed in this user. Set `MUSICBEE_GENRES` to a file as in [Your computer](#your-computer) |
| `Links only work in the same drive` | Use `--mode copy`, or an `--output` in the drive of the library |
| `The output can't be inside the library` | Choose another `--output` |
| A playlist appears as `keep` | It has no `action` in the description, or none of its tracks was found |
| A new genre is outside the tree | Add it to the genre tree in MusicBee |
| Some programs can't open a created file | Its path may be over 259 characters. Use a shorter `--output` |
| A message as in `library.yaml:12: ...` | Something is wrong in line 12 of the organization file |
| You want to log in with another account | Delete `.tidal_cache` or `.cache` |

## Development

```
source Adapter -> Reader -> Parser -> Track -> Index -> View -> Writer -> target Adapter
```

| Folder                          | Contents                                              |
|---------------------------------|-------------------------------------------------------|
| `playlist_organizer/`           | What is common, with no knowledge of any service      |
| `spotify/`, `tidal/`, `local/`  | One adapter each, with its reader, parser and writer  |
| `file/`                         | The same for the organization file, and its validation |
| `tests/`                        | Tests that use services in memory, with no account    |

| Document | Contents |
|----------|----------|
| [Architecture](docs/architecture.md) | Requirements, use cases, class diagrams, rules and decisions |
| [Reference](docs/reference.md) | Every class and method |
| [Creating an adapter](docs/creating-an-adapter.md) | How to support another service, step by step |

```powershell
python -m pytest
```

## License

[PolyForm Noncommercial 1.0.0](LICENSE.md). You can use, change and share this project, and
publish your own version of it, for any noncommercial purpose. Commercial use is only allowed
with the author's authorization.

* Contributions are accepted under the same license.
* Everyone uses their own TIDAL and Spotify keys, and follows the terms of those services.
* This is a personal project, with no guarantee of support. It isn't affiliated with TIDAL,
  Spotify or MusicBee.
