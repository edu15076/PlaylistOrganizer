# Architecture

What the project does, the rules it follows and how the code is divided. To use the program, see
the [README](../README.md). For each class and method, see the [reference](reference.md). To
support another service, see [Creating an adapter](creating-an-adapter.md).

* [Overview](#overview)
* [Requirements](#requirements)
* [Use cases](#use-cases)
* [Packages](#packages)
* [Class diagrams](#class-diagrams)
* [What happens in a run](#what-happens-in-a-run)
* [Rules in detail](#rules-in-detail)
* [Design decisions](#design-decisions)
* [Tests](#tests)
* [Known limits](#known-limits)

## Overview

The program reads tracks from a **source**, classifies them, and writes the groups in a
**target**. Both are *adapters*, and any adapter can be combined with any other.

```mermaid
flowchart LR
    subgraph source [Source adapter]
        Reader --> Parser
    end
    subgraph core [Core]
        Track --> Index --> View
    end
    subgraph target [Target adapter]
        Writer
    end
    Parser --> Track
    View --> Writer
    Writer --> Result[WriteResult]
```

| Word | Meaning |
|------|---------|
| Adapter | A place that can be read and written: `local`, `tidal`, `spotify` or `file` |
| Container | A playlist of a service, with the data in its description |
| Track | A recording in an album, with its metadata |
| Metadata item | One value of a track or container, such as the album. It knows how to unite and intersect itself |
| Tag tree | The genres of a track, one inside the other: `Metal{Black Metal{Blackgaze}}` |
| Index | A way to classify: by folder or by genre |
| View | One group made by an index, such as an album or a subgenre |
| Generated playlist | Made by this program: it has an `action` in the description |
| Handmade playlist | Has no `action`, so it is never changed |

## Requirements

### Functional requirements

| ID | The program must | Main code | Tests |
|----|------------------|-----------|-------|
| FR01 | Read tracks and genres from audio files | `LocalReader`, `GenreHierarchy` | `test_genre_hierarchy`, `test_library_to_folders` |
| FR02 | Read tracks and playlists from TIDAL and Spotify | `TidalReader`, `SpotifyReader` | `test_service_is_its_own_source`, `test_tidal_track_position_and_pages` |
| FR03 | Classify by artist and album | `FolderIndex` | `test_library_to_service` |
| FR04 | Classify by genre and subgenre, with optional `(Pure)` groups | `GenreIndex` | `test_library_to_service`, `test_without_pure_genres` |
| FR05 | Copy playlists as they are, with their names and order | `PlaylistIndex`, `ListView` | `test_playlists_as_they_are` |
| FR06 | Show what would be done before writing | `Writer.write(dry_run=True)` | `test_dry_run_changes_nothing` |
| FR07 | Create and update playlists as their `action` allows | `ServiceWriter` | `test_action_of_the_playlist_is_respected` |
| FR08 | Create folders on the computer, as links or copies | `LocalWriter` | `test_library_to_folders`, `test_copy_mode` |
| FR09 | Find each track in the target, and show the ones that weren't found | `ServiceWriter._find_tracks` | `test_between_services`, `test_track_that_does_not_exist` |
| FR10 | Let the user choose another version of a track | `read_versions`, `FileAdapter.remember` | `test_version_chosen_by_hand`, `test_corrected_id_and_missing_tracks` |
| FR11 | Export to a text file, and import from it | `FileWriter`, `FileReader` | `test_library_round_trip` |
| FR12 | Let that file define folders, names and the genre tree | `Rules`, `Naming` | `test_folders`, `test_names_and_genres_of_the_file` |
| FR13 | Show every problem of the file with its line | `Validator` | `test_errors_have_the_line` |
| FR14 | Choose the groups by name | `--only` | `test_only_reads_the_chosen_playlists` |
| FR15 | Create a playlist for each new album saved in TIDAL | `SavedAlbums` | `test_new_albums`, `test_owned_album_is_not_new` |
| FR16 | Show the folder of each TIDAL playlist that is in none | `pending_moves` | `test_folder_of`, `test_pending_moves` |
| FR17 | Put all the tracks in a single group | `AllIndex` | `test_all_the_tracks_together` |

### Non-functional requirements

| ID | Requirement | How it is met |
|----|-------------|---------------|
| NFR01 | Nothing is written by accident | Writing needs `--apply` |
| NFR02 | The music library is never changed | `LocalReader` only reads, and `LocalWriter` refuses an output inside the library |
| NFR03 | Another service can be added without changing the core | The core only knows the abstract classes |
| NFR04 | A source doesn't need the configuration of the target | The clients, readers and writers are only created when used |
| NFR05 | A failure in the middle doesn't damage the organization file | `Document.save` writes another file and then replaces the original |
| NFR06 | The limits of the services are respected | `TidalClient` waits 0.45 s between requests, and waits again after a 429 |
| NFR07 | Keys and logins stay out of the repository | `.env`, `.cache` and `.tidal_cache` are in `.gitignore` |
| NFR08 | The tests need no account | Services in memory, in `tests/fakes.py` |
| NFR09 | It runs in Python 3.12 or newer | Uses `type` aliases, generic classes and `itertools.batched` |

### Business rules

| ID | Rule |
|----|------|
| BR01 | A playlist without an `action` is never changed |
| BR02 | A generated playlist is found by its name, even if only the case, the accents or the punctuation changed. It is then renamed |
| BR03 | An album that has a generated playlist with another year or edition isn't created again |
| BR04 | A partial source, such as a file with `partial: true`, only adds tracks and never removes them |
| BR05 | The data in a playlist description is more relevant than the data of the service |
| BR06 | A track that is in many playlists receives the genres of all of them |
| BR07 | A group only has the genres that **all** its tracks have in common |
| BR08 | An album is incomplete when it has fewer files than its tags declare, and its name then ends in ` *` |
| BR09 | A `(Pure)` group only exists when it is smaller than the genre itself |
| BR10 | A genre that is inside many others is only placed in the ones that the file also has |
| BR11 | On the computer, an existing file is never overwritten |
| BR12 | What the user wrote in the organization file is kept when it is exported again |

## Use cases

```mermaid
flowchart LR
    user((User))
    developer((Developer))

    subgraph system [PlaylistOrganizer]
        UC01([UC01 Preview the organization])
        UC02([UC02 Apply the organization])
        UC03([UC03 Organize folders on the computer])
        UC04([UC04 Export to a file])
        UC05([UC05 Import a file])
        UC06([UC06 Copy playlists between services])
        UC07([UC07 Correct the version of a track])
        UC08([UC08 Protect or release a playlist])
        UC09([UC09 Create playlists of new albums])
        UC10([UC10 See the downloaded albums])
        UC11([UC11 See where each playlist goes])
        UC12([UC12 Log in to a service])
        UC13([UC13 Add a service])
        UC14([UC14 Find the tracks in the target])
    end

    services((TIDAL and Spotify))
    musicbee((MusicBee))

    user --- UC01
    user --- UC02
    user --- UC03
    user --- UC04
    user --- UC05
    user --- UC06
    user --- UC07
    user --- UC08
    user --- UC09
    user --- UC10
    user --- UC11
    developer --- UC13

    UC02 -. "«extend»" .-> UC01
    UC01 -. "«include»" .-> UC14
    UC05 -. "«include»" .-> UC14
    UC06 -. "«include»" .-> UC14
    UC07 -. "«extend»" .-> UC14
    UC14 -. "«include»" .-> UC12
    UC09 -. "«include»" .-> UC12
    UC11 -. "«include»" .-> UC12

    UC12 --- services
    UC14 --- services
    UC01 --- musicbee
```

UC12 only happens when one of the two adapters is a service. MusicBee is a file that is read, with
the genre tree.

| ID | Use case | Command or action |
|----|----------|-------------------|
| UC01 | Preview the organization | `python -m playlist_organizer --target tidal` |
| UC02 | Apply the organization | The same command with `--apply` |
| UC03 | Organize folders on the computer | `--target local --output D:/MusicOrganized` |
| UC04 | Export to a file | `--target file --file library.yaml --apply` |
| UC05 | Import a file | `--source file --file library.yaml --target tidal` |
| UC06 | Copy playlists between services | `--source tidal --target spotify --index playlist` |
| UC07 | Correct the version of a track | Edit `versions.json`, or `ids` in the file |
| UC08 | Protect or release a playlist | Edit `action` in the playlist description |
| UC09 | Create playlists of new albums | `python -m tidal.albums new` |
| UC10 | See the downloaded albums | `python -m tidal.albums downloaded` |
| UC11 | See where each playlist goes | `python -m tidal.folders` |
| UC12 | Log in to a service | Automatic, in the browser, the first time |
| UC13 | Add a service | [Creating an adapter](creating-an-adapter.md) |
| UC14 | Find the tracks in the target | Automatic |

### UC02 Apply the organization

| | |
|---|---|
| **Actor** | User |
| **Before** | The source and the target are configured in `.env` |
| **Main flow** | 1. The user runs the command without `--apply`.<br>2. The program reads the source, classifies the tracks and finds them in the target.<br>3. It shows a line for each group and the tracks that weren't found.<br>4. The user runs the same command with `--apply`.<br>5. The program writes each group and shows the same lines. |
| **Alternatives** | **2a.** The service has no saved login: UC12.<br>**3a.** A track is in another version: UC07, and back to 1.<br>**5a.** The playlist is handmade: it appears as `keep`, and nothing changes.<br>**5b.** The album exists in another edition: it appears as `keep`, with the name of that playlist. |
| **After** | Each generated playlist has the tracks of its group. A second run changes nothing |

### UC05 Import a file

| | |
|---|---|
| **Actor** | User |
| **Before** | A file made by UC04, or written by hand |
| **Main flow** | 1. The user chooses the file as the source.<br>2. The program checks the whole file.<br>3. `Rules` chooses the folder and the name of each group.<br>4. The groups and playlists are written as in UC02.<br>5. With `--apply`, the ids that were found and the missing tracks are saved in the file. |
| **Alternatives** | **2a.** Something is wrong: every problem is shown with its line, and nothing is written.<br>**4a.** The file is partial: the groups only receive tracks. |
| **After** | The next import uses the saved ids, that the user can correct |

### UC09 Create playlists of new albums

| | |
|---|---|
| **Actor** | User |
| **Before** | Albums saved in the TIDAL collection |
| **Main flow** | 1. The user runs `python -m tidal.albums new`.<br>2. The program lists the saved albums without a playlist.<br>3. With `--apply`, it creates a playlist for each one, with no genres.<br>4. The user moves them to `Listen Later`. |
| **Alternatives** | **2a.** The album is in the library, even with another name or edition: it is left out.<br>**2b.** A handmade playlist has its tracks: it is left out. |
| **After** | When the album is classified, the same playlist receives its genres |

## Packages

```mermaid
flowchart TD
    main["playlist_organizer.__main__<br>command line"]
    organizer[playlist_organizer.organizer]

    subgraph adapters [Adapters]
        local
        tidal
        spotify
        file
    end

    subgraph core [playlist_organizer]
        adapter
        reader
        writer
        index
        views
        models
        parser
        metadata
        naming
        settings
    end

    main --> organizer
    main -. only the chosen ones .-> adapters
    organizer --> adapter
    adapters --> adapter
    file --> hierarchy[local.hierarchy]
    tools["tidal.albums, tidal.folders<br>command line"] --> tidal
    tools --> local
    tools --> file
    adapter --> reader & writer & index & views
    index --> views
    reader --> models & parser
    writer --> models & views & settings
    views --> models & naming
    models --> metadata
    parser --> metadata
    metadata --> settings
```

| Package | Responsibility | Knows about |
|---------|----------------|-------------|
| `playlist_organizer` | Classification, playlist rules, command line | No service, except the list of adapters in `__main__` |
| `playlist_organizer.metadata` | The values, and how they are united | Nothing else in the core, except the default values in `settings` |
| `playlist_organizer.parser` | From raw data to metadata | `metadata` |
| `local` | Audio files, MusicBee and folders | The core |
| `tidal`, `spotify` | One service each | The core. The TIDAL tools also use `local` and `file` |
| `file` | The organization file | The core and `local.hierarchy` |

`playlist_organizer.__main__` also imports `FileError`, to show the problems of a file without the
Python error.

## Class diagrams

Only the most important members are here. The [reference](reference.md) has all of them. Abstract
methods are in italics, and the ones that are called on the class are underlined.

### Core

```mermaid
classDiagram
    class Organizer {
        +tracks TracksManager
        +views(indexes, only) list~View~
        +organize(indexes, dry_run, only) Iterator~WriteResult~
    }
    class Adapter {
        <<abstract>>
        +name str
        +is_partial bool
        +default_indexes tuple
        +reader Reader
        +writer Writer
        +tracks() TracksManager
        +views(index, tracks) list~View~
        +playlists(accepts) list~ListView~
        +select(views) list~View~
        +write(views, dry_run) Iterator~WriteResult~
        +remember(target, matches, missing)
        #_create_reader()* Reader
        #_create_writer()* Writer
    }
    class Reader {
        <<abstract>>
        +tracks()* TracksManager
        +playlists(accepts) Iterable~Playlist~
    }
    class ServiceReader {
        <<abstract>>
        +containers() ContainersManager
        #_raw_containers()* Iterable~dict~
        #_raw_tracks(container_id)* Iterable~dict~
    }
    class Writer {
        <<abstract>>
        +matches dict
        +write(views, dry_run)* Iterator~WriteResult~
    }
    class ServiceWriter {
        <<abstract>>
        +container_of(view, containers) Container
        #_containers()* ContainersManager
        #_find_by_isrc(isrcs)* dict
        #_search(track)* Iterable
        #_track_ids(container)* list~str~
        #_create(name, description)* str
        #_change_details(id, name, description)*
        #_add(id, track_ids)*
        #_replace(id, track_ids)*
    }
    class WriteResult {
        +name str
        +action str
        +added int
        +missing list~Track~
        +notes list~str~
    }
    class Playlist {
        +name str
        +tracks list~Track~
        +folder str
        +unavailable int
    }
    Organizer o-- "1" Adapter : source
    Organizer o-- "1" Adapter : target
    Adapter *-- "0..1" Reader
    Adapter *-- "0..1" Writer
    Reader <|-- ServiceReader
    Writer <|-- ServiceWriter
    Reader ..> Playlist : gives
    Writer ..> WriteResult : gives
    note for Organizer "Without a target, the source is used"
```

### Indexes and views

```mermaid
classDiagram
    class Index {
        <<abstract>>
        +name str
        +views(tracks)* list~View~
        +nested_views(tracks)* list~View~
    }
    class FolderIndex
    class AllIndex
    class AllView
    class GenreIndex {
        -_has_pure bool
    }
    class PlaylistIndex {
        +name str
    }
    class View {
        <<abstract>>
        +path tuple
        +tracks TracksManager
        +metadata ParsedMetadata
        +naming Naming
        +location str
        +is_partial bool
        +notes list~str~
        +name()* str
        +folder(track)* tuple
    }
    class ArtistView
    class AlbumView
    class GenreView
    class PureGenreView
    class ListView
    class Naming {
        +artist str
        +album str
        +incomplete str
        +genre str
        +subgenre str
        +pure str
        +artist_parts(path) tuple
        +album_parts(path) tuple
        +genre_parts(path) tuple
    }
    Index <|-- FolderIndex
    Index <|-- AllIndex
    Index <|-- GenreIndex
    View <|-- ArtistView
    View <|-- AlbumView
    View <|-- GenreView
    GenreView <|-- PureGenreView
    View <|-- ListView
    AllIndex ..> AllView : creates
    View <|-- AllView
    FolderIndex ..> ArtistView : creates
    FolderIndex ..> AlbumView : creates
    GenreIndex ..> GenreView : creates
    GenreIndex ..> PureGenreView : creates
    PlaylistIndex ..> ListView : asks the adapter for
    View --> "1" Naming
```

`views` gives every group, because playlists stand on their own. `nested_views` gives only the
deepest ones, because a folder already has the ones inside it.

### Models

```mermaid
classDiagram
    direction LR
    class Model {
        <<abstract>>
        +metadata Metadata
        +id str
        +name str
    }
    class Container
    class Track {
        +source str
        +ids dict
        +artist str
        +album str
        +album_path tuple
        +union(other) Track
    }
    class Manager~T~ {
        <<abstract>>
        +filter(items) Manager
    }
    class ContainersManager {
        +to_process() ContainersManager
    }
    class TracksManager {
        +merged(tracks)$ TracksManager
        +common_metadata TrackMetadata
    }
    Model <|-- Container
    Model <|-- Track
    Manager <|-- ContainersManager
    Manager <|-- TracksManager
    ContainersManager o-- "*" Container
    TracksManager o-- "*" Track
    Container *-- "1" ExtractedContainerMetadata
    Track *-- "1" TrackMetadata
```

### Metadata

```mermaid
classDiagram
    direction LR
    class Metadata {
        <<abstract>>
        +items dict
    }
    class MetadataOperationsMixin {
        <<abstract>>
        +union(other)
        +intersection(other)
    }
    class ExtractedContainerMetadata
    class TrackMetadata
    class ParsedMetadata {
        <<abstract>>
        +default()$ ParsedMetadata
        +from_tracks(merged_tracks)$ ParsedMetadata
    }
    class ParsedAlbumMetadata
    class ParsedPlaylistMetadata
    class ParsedListMetadata
    class ItemData {
        <<abstract>>
        +name str
        +data
        +union(other)*
        +intersection(other)*
    }
    class MetadataControlItem {
        <<abstract>>
    }
    class MetadataAttributeItem {
        <<abstract>>
    }
    class MetadataClassificationItem {
        <<abstract>>
    }
    class TagTree {
        +root TagTreeNode
        +from_paths(paths)$ TagTree
        +paths(leaves_only) list
        +find(path) TagTreeNode
    }
    Metadata <|-- ExtractedContainerMetadata
    Metadata <|-- TrackMetadata
    MetadataOperationsMixin <|-- TrackMetadata
    Metadata <|-- ParsedMetadata
    ParsedMetadata <|-- ParsedAlbumMetadata
    ParsedMetadata <|-- ParsedPlaylistMetadata
    ParsedMetadata <|-- ParsedListMetadata
    Metadata *-- "1..*" ItemData
    ItemData <|-- MetadataControlItem
    ItemData <|-- MetadataAttributeItem
    ItemData <|-- MetadataClassificationItem
    MetadataClassificationItem --> TagTree : tags
```

`union` is the operator `|` and `intersection` is `&` in the code. What they do depends on the kind of
item:

| Kind | Examples | `a \| b`: the same track in two places | `a & b`: what two tracks have in common |
|------|----------|---------------------------------------|----------------------------------------|
| Control | `action`, `process` | `a` | `a` |
| Attribute | `album`, `isrc` | The one that is filled. With both, the most specific class, and then `a` | The value if it is the same, otherwise empty |
| Classification | `tags` | Both trees together | Only the branches that both have |

### Parsers

```mermaid
classDiagram
    direction LR
    class Parser {
        <<abstract>>
        #_data_structure Mapping
        #_metadata_class type
        +parse(raw_data) Metadata
        #_pre_parse(raw_data)
        #_post_parse(parsed_data)
    }
    class ContainerParser {
        <<abstract>>
        #_description_structure Mapping
    }
    class TrackParser {
        <<abstract>>
        #_base_data_structure Mapping
    }
    class KeyType {
        <<abstract>>
        +key
        +get_data(data)*
        +is_in(data)* bool
    }
    class ItemParserFactory {
        <<abstract>>
        +factor() type
    }
    class ItemParser {
        <<abstract>>
        +parse(raw_data) ItemData
        #_parse_data(raw_data)*
    }
    Parser <|-- ContainerParser
    Parser <|-- TrackParser
    ContainerParser <|-- TidalPlaylistParser
    ContainerParser <|-- SpotifyPlaylistParser
    TrackParser <|-- TidalTrackParser
    TrackParser <|-- SpotifyTrackParser
    TrackParser <|-- LocalTrackParser
    TrackParser <|-- FileTrackParser
    Parser o-- "*" KeyType : keys of the structure
    Parser o-- "*" ItemParserFactory : ends of the structure
    ItemParserFactory ..> ItemParser : creates
```

A concrete parser has no code, only a map with the same form as the raw data. The keys of the map are
`KeyMapping`, `KeySequence` and `KeyClass`. At its ends are the factories, one for each type of value:
`StringParserFactory`, `IntParserFactory`, `BoolParserFactory`, `DateParserFactory`,
`TagTreeParserFactory` and `EnumParserFactory`.

### Adapters

```mermaid
classDiagram
    class Adapter {
        <<abstract>>
    }
    class LocalAdapter
    class TidalAdapter {
        +loose_playlists() set~str~
    }
    class SpotifyAdapter
    class FileAdapter {
        +document Document
    }
    class LocalReader
    class LocalWriter
    class GenreHierarchy {
        +tag_tree(raw_genres) TagTree
    }
    class TidalReader
    class TidalWriter
    class TidalClient
    class TidalAuth {
        +access_token() str
        +refresh()
    }
    class SavedAlbums {
        +new() list~Album~
        +create_playlist(album) int
    }
    class SpotifyReader
    class SpotifyWriter
    class Spotify {
        <<spotipy>>
    }
    Adapter <|-- LocalAdapter
    Adapter <|-- TidalAdapter
    Adapter <|-- SpotifyAdapter
    Adapter <|-- FileAdapter
    LocalAdapter ..> LocalReader
    LocalAdapter ..> LocalWriter
    LocalReader --> GenreHierarchy
    TidalAdapter ..> TidalReader
    TidalAdapter ..> TidalWriter
    TidalWriter --> TidalReader
    TidalReader --> TidalClient
    TidalWriter --> TidalClient
    TidalClient --> TidalAuth
    SavedAlbums --> TidalClient
    SpotifyAdapter ..> SpotifyReader
    SpotifyAdapter ..> SpotifyWriter
    SpotifyWriter --> SpotifyReader
    SpotifyReader --> Spotify
    SpotifyWriter --> Spotify
```

| | `local` | `tidal` | `spotify` | `file` |
|---|---|---|---|---|
| Reader | `Reader` | `ServiceReader` | `ServiceReader` | `Reader` |
| Writer | `Writer` | `ServiceWriter` | `ServiceWriter` | `Writer` |
| Groups | Nested | All | All | All |
| Folders | Real | Moved by hand | In the name | In `folders` |
| Description limit | None | 500 characters | 300 characters | None |

### Organization file

```mermaid
classDiagram
    class FileAdapter {
        +document Document
        +select(views) list~View~
        +remember(target, matches, missing)
    }
    class Document {
        +data CommentedMap
        +is_partial bool
        +organization Mapping
        +tracks Mapping
        +playlists list
        +section(name, parent) CommentedMap
        +raw_tracks() Iterator
        +save()
    }
    class Validator {
        +errors() Iterator
    }
    class FileError
    class FileReader
    class FileWriter {
        +add_ids(track, ids)$
    }
    class KnownTracks {
        +add(key, isrc, artist, album, title, disc, number)
        +find(isrc, artist, album, title, disc, number) str
    }
    class Rules {
        +apply(views) list~View~
    }
    class FolderRule {
        +folder str
        +index str
        +only frozenset
        +accepts(view) bool
    }
    class Naming
    FileAdapter *-- "1" Document
    FileAdapter ..> FileReader
    FileAdapter ..> FileWriter
    FileAdapter ..> Rules
    Document ..> Validator : checks with
    Document ..> FileError : raises
    FileReader --> Document
    FileWriter --> Document
    FileWriter *-- "1" KnownTracks
    Rules *-- "*" FolderRule
    Rules *-- "1" Naming
```

## What happens in a run

`python -m playlist_organizer --source local --target tidal --apply`:

```mermaid
sequenceDiagram
    actor User
    participant Main as __main__
    participant Organizer
    participant Source as LocalAdapter
    participant Index
    participant Target as TidalAdapter
    participant Writer as TidalWriter

    User->>Main: command
    Main->>Organizer: organize(indexes, dry_run, only)
    Organizer->>Source: tracks()
    Source-->>Organizer: TracksManager
    loop each index
        Organizer->>Target: views(index, tracks)
        Target->>Index: views(tracks)
        Index-->>Target: views
        Target-->>Organizer: views
    end
    Organizer->>Source: select(views)
    Source-->>Organizer: chosen views
    Note over Organizer: keeps the ones that match --only
    Organizer->>Target: write(views, dry_run)
    Target->>Writer: write(views, dry_run)
    Writer->>Writer: read the playlists and find the tracks
    loop each view
        Writer->>Writer: create, override, update or keep
        Writer-->>Main: WriteResult
        Main-->>User: one line
    end
    opt with --apply
        Organizer->>Source: remember(target, matches, missing)
    end
```

* The target chooses between `views` and `nested_views`, because only it knows if it has folders.
* The results are generators, so each line appears when its group is written.
* With `--index playlist`, `Source.playlists(only)` also gives the playlists. When two groups would
  have the same name in the same folder, the second one receives ` (2)`.

## Rules in detail

### What is done with each playlist

`ServiceWriter._write_view`:

```mermaid
flowchart TD
    start([A view]) --> found{Any of its tracks<br>was found?}
    found -- no --> keep1[keep: no track was found]
    found -- yes --> exists{Is there a playlist<br>with this name?}
    exists -- no --> edition{An album with another<br>year or edition?}
    edition -- yes --> keep2[keep: already exists as ...]
    edition -- no --> create[create]
    exists -- yes --> action{Its action}
    action -- keep or none --> keep3[keep]
    action -- update --> update[update: add what is missing]
    action -- override --> partial{Is the source partial?}
    partial -- yes --> update
    partial -- no --> override[override: replace the tracks<br>and the description]
```

* The generated playlists are searched before the handmade ones with the same name.
* `override` only writes what is different: the tracks, the name or the description.
* A partial source also fills the description of an album that had no genres, as the ones made by
  `tidal.albums`.

### How a track is found in a service

`ServiceWriter._find_tracks` uses the first one that works:

```mermaid
flowchart LR
    A[Its own id, when the<br>source is the target] --> B[The id in the<br>organization file]
    B --> C[versions.json]
    C --> D[ISRC, with the same<br>album first]
    D --> E[Name and artist]
    E --> F[Missing]
```

Names are compared without case, accents, spaces and punctuation. In classical music, the
result may also be `Composer: Name` and have more words, and `II` is the same as `2`.

On the computer only the ISRC is used. In the organization file, a track is the same when it has the
same ISRC and album, or the same artist, album, name and position.

### The genres of a file

A file only has a list, such as `Blackgaze, Black Metal, Metal`. `GenreHierarchy` finds the place of
each one:

1. The tree of the organization file comes first, and then the one of MusicBee.
2. When a genre is in many branches, the ones whose parents are also in the list are used. Deathcore
   with Metalcore and Metal is `Metal/Metalcore/Deathcore`, and isn't inside Death Metal.
3. Without any, the branch with the fewest missing parents is used.
4. A genre that is in no tree becomes a main genre.

### The description of a playlist

```
action=override process=True type=album complete=True album="Two Hunters" tags="Metal{Black Metal}"
```

| Key | Used in | Default when it isn't there |
|-----|---------|-----------------------------|
| `action` | Target | `keep` |
| `process` | Source | `False` |
| `type` | TIDAL tools | Empty |
| `complete` | Source | `False` |
| `album`, `artist`, `release_date` | Source | Empty: the data of the service is used |
| `tags` | Source, TIDAL tools | No genre |
| `override_metadata` | Source | `False` |

Text that isn't in this form is ignored. When the description doesn't fit in the limit of the service,
only `action` is written, so that the playlist isn't read later with part of its data missing.

## Design decisions

| Decision | Reason | Cost |
|----------|--------|------|
| The control data is in the playlist description | It goes with the playlist, with no database | It is visible, and limited to 300 or 500 characters |
| Without `action` means handmade | The safe option is the default | A generated playlist whose description is erased is no longer updated |
| `--apply` instead of a confirmation | The same command can be read calmly and then repeated | It has to be run twice |
| Parsers are data and not code | A new service only describes its format | It takes longer to understand the first one |
| Metadata items know how to unite themselves | The rule of each kind is in a single place | Many small classes |
| Adapters are created by functions in `__main__` | A service that isn't used doesn't need its dependencies | A new adapter has to be added there |
| YAML with `ruamel.yaml` | Keeps the comments and gives the line of each error | Slower than PyYAML |
| `tinytag` for the audio tags | It is only for reading, and its MIT license fits the one of the project | The tests write their own small FLAC files |
| The official TIDAL API | Unofficial clients break its terms | It has no access to folders |

## Tests

```powershell
python -m pytest
```

| File | What it checks |
|------|----------------|
| `test_core.py` | Tag trees, descriptions, union and intersection, MusicBee tree |
| `test_adapters.py` | The same behavior in every service, folders on the computer, special cases of each service |
| `test_file.py` | Export, import, rules, errors with lines and the command line |
| `test_new_albums.py` | New albums, from listening to classified |
| `test_folders.py` | Folder of each TIDAL playlist |
| `test_tidal_auth.py` | Login and renewal of the token |
| `test_documentation.py` | Every class, method, option and setting is documented, and the adapter of the guide works |

`fakes.py` has a TIDAL and a Spotify in memory, and `conftest.py` creates a small music library.
The tests that use the `service` fixture run once for each service.

## Known limits

* Playlists aren't moved between TIDAL folders: its API refuses it and the site blocks automated
  browsers.
* The Spotify API requires Premium in the account that owns the app.
* On Spotify, replacing a playlist with more than 100 tracks takes many requests. A failure in the
  middle leaves it incomplete until the next run. On TIDAL, the old tracks are only removed at the
  end.
* Playlists and folders that no longer have a group aren't deleted.
* The computer needs a genre tree, even with `--index folder`.
* `Manager.filter` only compares equal values.
