# Reference

Every module, class and method of the project. [Architecture](architecture.md) explains how they work
together.

A name that starts with `_` is for the class itself and its subclasses. **Abstract** methods must
be written by the subclass. Special methods, such as `__or__`, are described in the text of their
class with the operator that uses them.

* [Core](#core): [command line](#playlist_organizer__main__),
  [organizer](#playlist_organizerorganizer), [adapter](#playlist_organizeradapterabstract),
  [reader](#playlist_organizerreaderabstract), [writer](#playlist_organizerwriterabstract),
  [indexes](#playlist_organizerindexabstract), [views](#playlist_organizerviews),
  [naming](#playlist_organizernaming), [models](#playlist_organizermodels),
  [settings](#playlist_organizersettings)
* [Metadata](#metadata) and [parsers](#parsers)
* [Computer](#computer)
* [TIDAL](#tidal)
* [Spotify](#spotify)
* [Organization file](#organization-file)

# Core

## `playlist_organizer.__main__`

The command line. `INDEXES` has the classifications and `ADAPTERS` the function that creates each
adapter, both by the name used in the options.

| Function | What it does |
|----------|--------------|
| `create_spotify(args)` | Creates the Spotify adapter |
| `create_tidal(args)` | Creates the TIDAL adapter |
| `create_file(args)` | Creates the file adapter. Ends the program without `--file`, or when the file would be both the source and the target |
| `create_local(args)` | Creates the computer adapter, with `--library` or `MUSIC_LIBRARY` |
| `parse_args(argv)` | Reads the options |
| `main(argv)` | Runs the program, and shows the problems of a file as a message |
| `run(args)` | Organizes, and shows a line for each group, the missing tracks and the total |

## `playlist_organizer.organizer`

### `Organizer`

`Organizer(source, target=None)` classifies the tracks of an adapter and writes the result in
another one. Without a target, the source is used.

| Member | What it does |
|--------|--------------|
| `tracks` | The tracks of the source, read only once |
| `views(*indexes, only)` | The groups of the indexes that the source selects and `only` accepts, and then the playlists, if `PlaylistIndex` was given |
| `_assure_unique_names(groups, playlists)` | Adds ` (2)` to a playlist whose name is already used in the same folder |
| `organize(*indexes, dry_run=True, only)` | Writes the views and gives each `WriteResult`. After the last one, tells the source what was found, unless it is a dry run |

## `playlist_organizer.adapter.abstract`

### `Adapter`

Abstract. Puts together how to read and how to write in a place.

| Attribute | Default | Meaning |
|-----------|---------|---------|
| `name` | Required | Unique name. It tells where the id of a track is valid |
| `is_partial` | `False` | Its tracks are only a part of the groups, so nothing is removed from them |
| `default_indexes` | `folder`, `genre` | What is used without `--index` |
| `_is_nested` | `False` | As a target, a folder has others inside it |

| Member | What it does |
|--------|--------------|
| `_create_reader()` | **Abstract.** Creates the reader |
| `_create_writer()` | **Abstract.** Creates the writer |
| `reader` | The reader, created the first time it is used |
| `writer` | The writer, created the first time it is used |
| `tracks()` | The tracks of the reader |
| `views(index, tracks)` | The groups in the form this target needs: all of them, or only the deepest ones |
| `playlists(accepts)` | The accepted playlists as `ListView`, with a note when some items aren't available |
| `select(views)` | As a source, chooses which groups are made. By default, all |
| `write(views, dry_run=True)` | Writes with the writer |
| `remember(target, matches, missing)` | As a source, receives the ids found in the target. By default, does nothing |

## `playlist_organizer.reader.abstract`

### `Playlist`

Dataclass with a playlist as it is: `name`, `tracks`, `folder`, and `unavailable`, with how many
items the service has but doesn't give.

### `Reader`

Abstract. `Reader(source)` receives the name of the adapter. `_track_parser` is the parser of its
tracks.

| Method | What it does |
|--------|--------------|
| `tracks()` | **Abstract.** Gives all the tracks |
| `playlists(accepts)` | The playlists whose name is accepted. By default, none |
| `_parse_track(raw_track)` | Creates a `Track` from the raw data |

### `ServiceReader`

Abstract, from `Reader`. The tracks come from the playlists with `process=True`.
`_container_parser` is the parser of its playlists.

| Method | What it does |
|--------|--------------|
| `_raw_containers()` | **Abstract.** The raw playlists |
| `_raw_tracks(container_id)` | **Abstract.** The raw tracks of a playlist, in order |
| `containers()` | All the playlists, without their tracks |
| `tracks()` | The tracks of the playlists to process, with the repeated ones united |
| `playlists(accepts)` | The accepted playlists, with or without `process` |
| `_items_count(raw_container)` | How many items the service says the playlist has. By default 0, which is unknown |
| `_parsed_containers()` | Each playlist with its raw data |

## `playlist_organizer.writer.abstract`

| Function | What it does |
|----------|--------------|
| `read_versions()` | Reads `versions.json`: `{service: {"Artist - Album - Name": id}}` |

### `WriteResult`

Dataclass with what was done to a group: `name`, `action`, `added`, `missing` and `notes`.

### `Writer`

Abstract. `matches` has the id in the target of each track that was found.

| Method | What it does |
|--------|--------------|
| `write(views, dry_run=True)` | **Abstract.** Writes each view and gives its `WriteResult`. With `dry_run`, only gives the result |

### `ServiceWriter`

Abstract, from `Writer`. `ServiceWriter(target)` writes each view in the playlist with the same name.
The rules are in [Architecture](architecture.md#rules-in-detail). `_description_limit` is the longest
description, and `_has_folders = False` puts the folder in the name.

| Method | What it does |
|--------|--------------|
| `_containers()` | **Abstract.** The playlists that exist |
| `_find_by_isrc(isrcs)` | **Abstract.** `{isrc: {track id: album name}}` |
| `_search(track)` | **Abstract.** Id, name and artist of the candidates for a track |
| `_track_ids(container)` | **Abstract.** The ids of the tracks of a playlist, in order |
| `_create(name, description)` | **Abstract.** Creates an empty playlist and returns its id |
| `_change_details(container_id, name, description)` | **Abstract.** Changes the name and the description |
| `_add(container_id, track_ids)` | **Abstract.** Adds to the end |
| `_replace(container_id, track_ids)` | **Abstract.** Leaves the playlist with exactly these tracks |
| `write(views, dry_run=True)` | Finds all the tracks and writes each view |
| `_name(view)` | The name of the playlist, with the folder when the service has none |
| `container_of(view, containers)` | The playlist of a view: generated with the same name, generated with a similar name, generated without the year if the view is partial, or handmade with the same name |
| `_other_edition(view, containers)` | A generated playlist of the same album with another year or edition |
| `_write_view(view, containers, ids, dry_run)` | Decides between `create`, `override`, `update` and `keep`, and does it |
| `_description(view, result)` | The metadata as text, or only the `action` when it doesn't fit |
| `_find_tracks(tracks)` | The id of each track in the target |
| `version_key(track)` | `Artist - Album - Name`, as in `versions.json` |
| `_best_id(track, albums)` | Among the albums with the same recording, the one with the same name, or the first |
| `_is_same(track, name, artist)` | If a search result is the track |
| `_is_same_name(name, found)` | Compares names, and accepts `Composer: Name` with more details |
| `_words(text)` | Counts the words, with roman numerals as numbers |
| `_without_edition(name)` | The normalized name without the year and texts such as `(2017 Remaster)` |
| `_without_year(name)` | The name without `(1991)` |
| `_normalized(text)` | Without case, accents, spaces and punctuation |

## `playlist_organizer.index.abstract`

### `Index`

Abstract. A way to classify tracks. `name` is used in `--index`.

| Method | What it does |
|--------|--------------|
| `views(tracks)` | **Abstract.** Every group |
| `nested_views(tracks)` | **Abstract.** Only the deepest groups |
| `_create_views(view_class, tracks, get_paths)` | Groups the tracks by the paths that `get_paths` gives, ignoring case. The most common spelling is used |

## `playlist_organizer.index.all`

### `AllIndex`

From `Index`, with the name `all`.

| Method | What it does |
|--------|--------------|
| `views(tracks)` | A single group with all the tracks |
| `nested_views(tracks)` | The same group |

## `playlist_organizer.index.folder`

### `FolderIndex`

From `Index`, with the name `folder`.

| Method | What it does |
|--------|--------------|
| `views(tracks)` | The artists and the albums |
| `nested_views(tracks)` | Only the albums |

## `playlist_organizer.index.genre`

### `GenreIndex`

From `Index`, with the name `genre`. `GenreIndex(has_pure=True)` also makes the `(Pure)` groups.

| Method | What it does |
|--------|--------------|
| `views(tracks)` | Main genres, subgenres and pure groups |
| `nested_views(tracks)` | Only the deepest genres, with their whole path |
| `_short(paths)` | Reduces each path to the main genre and the last one, without repeating |
| `_genres(track)` | The short paths of all the genres of a track |
| `_deepest_genres(track)` | The whole paths of the genres with no other inside |
| `_pure_genres(track)` | The genre of a track that only has one, otherwise nothing |

## `playlist_organizer.index.playlist`

### `PlaylistIndex`

With the name `playlist`. It only marks that the playlists are copied as they are, because the
adapter gives them.

## `playlist_organizer.views`

### `View`

Abstract. `View(path, tracks)` is a group of tracks, that doesn't know where it will be written.
`category` is the main folder on the computer and `_metadata_class` the class of its metadata.

| Attribute | Meaning |
|-----------|---------|
| `path` | The parts that identify the group |
| `tracks` | The tracks, in order |
| `metadata` | What goes in the description |
| `naming` | How it is named |
| `location` | The folder where it goes, as in `Rock/Genres`, or `None` |
| `is_partial` | There may be other tracks besides these |
| `notes` | Warnings to show |

| Member | What it does |
|--------|--------------|
| `name` | **Abstract.** The name of the playlist |
| `folder(track)` | **Abstract.** The folder of a track, as a tuple |
| `_ordered(tracks)` | Orders by artist, date, album, disc and number |
| `_create_metadata()` | Creates the metadata with what the tracks have in common |
| `_albums_with_many_discs` | The albums that have a second disc |
| `_disc_folder(track)` | `CD 1`, only for the albums with many discs |
| `_album_folder(track)` | The folder of the album, with the disc |

### `ArtistView`

From `View`: all the tracks of an artist.

| Member | What it does |
|--------|--------------|
| `name` | The artist |
| `folder(track)` | The folder of the album |

### `AlbumView`

From `View`: an album.

| Member | What it does |
|--------|--------------|
| `name` | `Artist/(Year) Album`, with ` *` when it is incomplete |
| `folder(track)` | The folder of the album, the same for all its tracks |

### `GenreView`

From `View`: a genre or subgenre.

| Member | What it does |
|--------|--------------|
| `name` | `Genre/Subgenre` |
| `_name_parts` | The parts of the name, with all the levels on the computer |
| `folder(track)` | The genre, and inside it the folder of the album |

### `PureGenreView`

From `GenreView`: the tracks that have no other genre.

| Member | What it does |
|--------|--------------|
| `name` | The one of the genre with ` (Pure)` |

### `AllView`

From `View`: all the tracks. `title` is its name.

| Member | What it does |
|--------|--------------|
| `name` | `All in One Place` |
| `folder(track)` | The name of the group, and inside it the folder of the album |

### `ListView`

From `View`. `ListView(name, tracks, location=None)` is a playlist copied as it is.

| Member | What it does |
|--------|--------------|
| `_ordered(tracks)` | Keeps the order of the playlist |
| `_create_metadata()` | Default metadata, that says nothing about the genres |
| `name` | The name of the playlist |
| `folder(track)` | The playlist, and inside it the folder of the album |

## `playlist_organizer.naming`

### `Naming`

Dataclass with the templates of the names: `artist`, `album`, `incomplete`, `genre`, `subgenre` and
`pure`. Each `/` separates a folder from what is inside it.

| Method | What it does |
|--------|--------------|
| `allowed_fields()` | What can be between braces in each template |
| `error_in(name, template)` | What is wrong in a template, or `None` |
| `_fields(template)` | The names between braces |
| `artist_parts(path)` | The parts of the name of an artist |
| `album_parts(path)` | The parts of the name of an album. Without a year, its parentheses are also taken out |
| `genre_parts(path)` | The parts of the name of a genre or subgenre |
| `_parts(template, **values)` | Splits by `/` before filling, because of names such as AC/DC |

## `playlist_organizer.models`

### `Model`

Abstract. `Model(metadata)`. Two models of the same class are equal when their ids are the same.

| Member | What it does |
|--------|--------------|
| `id` | The id in the metadata |
| `name` | The name in the metadata |

### `Container`

From `Model`: something of a service that holds tracks, such as a playlist.

### `Track`

From `Model`. `Track(metadata, source, ids=None)`: `source` is the adapter where the id is valid,
and `ids` has the ones known in other adapters. `a < b` uses the order of the playlists, and `a | b`
unites what is known about the same track.

| Member | What it does |
|--------|--------------|
| `artist` | The artist of the album, the one of the track, or `Unknown Artist` |
| `album` | The album, or `Unknown Album` |
| `album_path` | `("Artist", "(Year) Album")` |
| `_comparison_key` | Artist, date, album, disc, number, name and id |

### `Manager`

Abstract and generic. `Manager(objects)` is a sequence of models that isn't changed.

| Method | What it does |
|--------|--------------|
| `filter(*items)` | The ones that have all these metadata items with the same value |

### `ContainersManager`

From `Manager`, with containers.

| Method | What it does |
|--------|--------------|
| `to_process()` | Only the ones with `process=True` |

### `TracksManager`

From `Manager`, with tracks.

| Member | What it does |
|--------|--------------|
| `merged(tracks)` | Creates it with the tracks that have the same id united |
| `common_metadata` | What all the tracks have in common |

## `playlist_organizer.settings`

Reads `.env`. The values are listed in the [README](../README.md#settings).

# Metadata

## `playlist_organizer.metadata.abstract`

### `Metadata`

Abstract. `Metadata(*items)` keeps the items in `items`, by name, and as attributes such as
`item__album`. It fails when one of `_required_metadata_items` is missing or when there is another
one. As text, it has the form of a description, without the items in `_str_filter_out`.

| Method | What it does |
|--------|--------------|
| `_assert_all_required_metadata_items_present()` | Fails when an item is missing |
| `_assert_no_extra_metadata_is_present()` | Fails when there is an unknown item |
| `_add_attrs_from_items()` | Creates the `item__` attributes |
| `_accepts(item)` | If the item is of one of the required classes |

## `playlist_organizer.metadata.metadata`

| Class | Metadata of |
|-------|-------------|
| `ExtractedContainerMetadata` | A playlist that was read |
| `TrackMetadata` | A track. Can be united and intersected |
| `ParsedAlbumMetadata` | An album that is written |
| `ParsedPlaylistMetadata` | An artist or genre that is written |
| `ParsedListMetadata` | A playlist that is copied. Only `action` and `type` |

### `ParsedMetadata`

Abstract, base of the last three. `_default_items` has the values from the settings.

| Method | What it does |
|--------|--------------|
| `default()` | Only the default values |
| `from_tracks(merged_tracks)` | The default values and what the tracks have in common |

## `playlist_organizer.metadata.mixins`

### `MetadataOperationsMixin`

Abstract. `a | b` unites the items one by one, unless one of the sides has
`override_metadata=True`, which is then used alone. `a & b` intersects them one by one.

| Member | What it does |
|--------|--------------|
| `_override_metadata` | The value of `override_metadata` |

## `playlist_organizer.metadata.items.abstract.metadata_item`

### `ItemData`

Abstract. `ItemData(data)` is one value, with a class for each meaning. It is false when it is empty.
As text, it is `name=value`, with quotes when there are spaces, or nothing when it is empty. `|` and
`&` are abstract.

## `playlist_organizer.metadata.items.abstract.item_types`

| Class | `a \| b` | `a & b` |
|-------|----------|---------|
| `MetadataControlItem` | `a` | `a` |
| `MetadataAttributeItem` | The filled one. With both, the one of the subclass, and then `a` | The value if it is the same, otherwise empty |
| `MetadataClassificationItem` | The union of the data | The intersection of the data |

## `playlist_organizer.metadata.items.items`

| Class | Name | Meaning |
|-------|------|---------|
| `MetadataControlItemProcess` | `process` | If the playlist is read as a source |
| `MetadataControlItemAction` | `action` | What can be done to the playlist: `Action.KEEP`, `OVERRIDE` or `UPDATE` |
| `MetadataControlItemOverrideMetadata` | `override_metadata` | Ignores the other playlists of the same track |
| `MetadataAttributeItemContainerID` | `container_id` | Id of the playlist |
| `MetadataAttributeItemContainerName` | `container_name` | Name of the playlist |
| `MetadataAttributeItemType` | `type` | `album` or `playlist` |
| `MetadataAttributeItemComplete` | `complete` | If the album has all its tracks |
| `MetadataAttributeItemTrackReleaseDate` | `release_date` | Date, from the track |
| `MetadataAttributeItemTrackArtist` | `artist` | Artist of the album, from the track |
| `MetadataAttributeItemTrackAlbum` | `album` | Album, from the track |
| `MetadataAttributeItemReleaseDate` | `release_date` | Date, from the description. More relevant than the one of the track |
| `MetadataAttributeItemArtist` | `artist` | Artist, from the description. More relevant than the one of the track |
| `MetadataAttributeItemAlbum` | `album` | Album, from the description. More relevant than the one of the track |
| `MetadataAttributeItemDiscNumber` | `disc_number` | Disc |
| `MetadataAttributeItemTrackNumber` | `track_number` | Position in the disc |
| `MetadataAttributeItemTrackName` | `track_name` | Name of the track |
| `MetadataAttributeItemTrackID` | `track_id` | Id in the source |
| `MetadataAttributeItemTrackISRC` | `isrc` | Code of the recording |
| `MetadataAttributeItemPerformer` | `performer` | Main artist of the track |
| `MetadataClassificationItemTags` | `tags` | Genres, as a `TagTree` |
| `MetadataAttributeItemArtistID` | `artist_id` | Not used yet |
| `MetadataAttributeItemAlbumID` | `album_id` | Not used yet |

# Parsers

## `playlist_organizer.parser.description`

| Function | What it does |
|----------|--------------|
| `parse_description(description)` | `{key: value}` from `key=value other="with spaces"`. Text in another form is ignored |

## `playlist_organizer.parser.parsers`

### `ContainerParser`

Abstract, from `Parser`: the metadata of a playlist. `_description_structure` reads the description.

| Method | What it does |
|--------|--------------|
| `_pre_parse(raw_data)` | Changes the `description` from text to a map |

### `TrackParser`

Abstract, from `Parser`: the metadata of a track. `_base_data_structure` reads the description of the
playlist where it was found, that comes in `BASE_DATA_KEY`.

| Method | What it does |
|--------|--------------|
| `_pre_parse(raw_data)` | Changes that description from text to a map |

## `playlist_organizer.parser.item_parsers`

`MetadataControlItemActionParser` is the factory that reads the `action`. An unknown value is `keep`.

## `playlist_organizer.parser.abstract_parsers.parser`

### `Parser`

Abstract. Reads raw data as `_data_structure` describes, and creates a `_metadata_class`.

| Method | What it does |
|--------|--------------|
| `parse(raw_data)` | Creates the metadata |
| `_pre_parse(raw_data)` | Prepares the raw data. By default, changes nothing |
| `_post_parse(parsed_data)` | Changes the items before the metadata is created. By default, nothing |
| `_parse(raw_data, data_structure, data_path)` | Goes through the structure. Two items with the same name are united |

### `ItemParser`

Abstract. `ItemParser(data_path)` reads one value. `_data_cls` is the item that it creates and
`_default_raw_data` is used when there is no value.

| Method | What it does |
|--------|--------------|
| `parse(raw_data)` | Follows the path and creates the item |
| `_parse_data(raw_data)` | **Abstract.** Converts the value |
| `_parse_valid_data(raw_data=None)` | Converts the value, or the default one when it is empty |

### `KeyType`

Abstract. `KeyType(key)` tells how to go one level deeper in the raw data. The subclasses are
`KeyMapping` for `data["key"]`, `KeySequence` for `data[0]` and `KeyClass` for `data.key`.

| Method | What it does |
|--------|--------------|
| `get_data(data)` | **Abstract.** The value of the key |
| `is_in(data)` | **Abstract.** If the key exists |

## `playlist_organizer.parser.abstract_parsers.mixins`

Each class has a `_parse_data(raw_data)` that converts the value, and its default.

| Class | Result | Default |
|-------|--------|---------|
| `BoolParserMixin` | `True` only for `true`, in any case | `False` |
| `IntParserMixin` | Number, also from `3/12` | `1` |
| `StringParserMixin` | Text | Empty |
| `TagTreeParserMixin` | `TagTree` | Empty tree |
| `DateParserMixin` | Date, from the year, the month or the day | `None` |
| `EnumParserMixin` | Member of `_enum_class` with this name, in any case | Chosen in the factory |

## `playlist_organizer.parser.abstract_parsers.parser_factory`

### `ItemParserFactory`

Abstract. `ItemParserFactory(data_cls, **kwargs)` creates the parser of an item, with the mixin of the
factory. `kwargs` are attributes of the parser. A factory can be called as if it was the parser
class.

| Method | What it does |
|--------|--------------|
| `factor()` | Creates the class of the parser |

The subclasses only choose the mixin: `BoolParserFactory`, `IntParserFactory`,
`StringParserFactory`, `TagTreeParserFactory`, `DateParserFactory` and `EnumParserFactory`.

## `playlist_organizer.parser.abstract_parsers.tag_tree`

### `TagTree`

`TagTree("Metal{Black Metal,Doom Metal}")` is a tree of genres. A branch such as `&Metal/Black Metal`
is a reference to another one. `a | b` has the branches of both, and `a & b` only the common ones.

| Method | What it does |
|--------|--------------|
| `from_paths(paths)` | Creates a tree from tuples such as `("Metal", "Black Metal")` |
| `paths(leaves_only=False)` | The path of each genre, or only of the ones with no other inside |
| `find(path, root=None)` | The node in a path, or `None` |
| `remove(path)` | Takes out a node and returns it |
| `add_reference(path, reference_path)` | Puts a node also inside another one |
| `drop_references()` | Forgets the references, whose nodes stay as common ones |
| `normalized()` | Makes the references show the current nodes again |
| `to_raw_string()` | The text of the tree, with the references written in full |
| `_base_dict(representation)` | Changes the text to nested maps |
| `_base_create_from_dict(root, base_dict)` | Changes the nested maps to nodes |
| `_find_reference_targets(base_dict)` | Finds the branches that start with `&` |
| `_parse_reference_targets(reference_targets)` | Changes them to `_Reference` |
| `_replace_by_reference(reference)`, `_replace_by_references()` | Change the text of the references to the nodes |
| `_replace_to_reference(reference)`, `_replace_to_references()` | Change the nodes back to the text |
| `_paths(root, path, leaves_only)` | The recursion of `paths` |

`_Reference` is a dataclass with `reference_path`, the node that is referred to, and `path`, where the
reference is. Its `reference` property is the text with `&`.

### `TagTreeNode`

`TagTreeNode(tag, *children)` is a genre with the ones inside it. It is false when there is none.

| Method | What it does |
|--------|--------------|
| `add_child(child)` | Puts a node inside this one |
| `find_child(child_tag)` | The node with this name, or `None` |
| `remove_child(child)` | Takes out a node and returns it |

# Computer

## `local.adapter`

### `LocalAdapter`

`LocalAdapter(library, genres, output=None, mode=WriteMode.LINK)`, from `Adapter`. `genres` is the
file with the tree of MusicBee.

| Method | What it does |
|--------|--------------|
| `_create_reader()` | Creates the reader, with the genre tree |
| `_create_writer()` | Creates the writer. Fails without `output` |

## `local.hierarchy`

### `GenreHierarchy`

`GenreHierarchy(path=None, tree=None)` knows which genre is inside the other. `path` is the file of
MusicBee, and `tree`, with nested maps, is more relevant.

| Method | What it does |
|--------|--------------|
| `tag_tree(raw_genres)` | The `TagTree` of a list of genres |
| `_tree_paths(tree, parent)` | The path of each genre of `tree` |
| `_file_paths(path)` | The path of each genre of the file, from its indentation |
| `_clean(genre)` | Takes out the symbols that have a meaning in the text of a tree |
| `_genre_paths(genre, known)` | Where a genre is, given the others of the track |

## `local.parser.parser`

`LocalTrackParser` describes the tags of a file.

## `local.reader`

### `LocalReader`

`LocalReader(source, library, hierarchy)`, from `Reader`. It never changes the files.

| Member | What it does |
|--------|--------------|
| `tracks()` | A track for each audio file |
| `_tracks` | The tracks, read only once |
| `_read_tags()` | Each file with its tags, with the names that the parser uses |
| `_as_list(value)` | A list, even when there is a single value |
| `_album_key(tags)` | Artist and name of the album |
| `_complete_albums(all_tags)` | The albums with as many files as they declare |
| `_declared_total(tags)` | The total of tracks in the tags, or 0 |

## `local.writer`

`WriteMode` is `LINK`, a second name for the same file, or `COPY`.

### `LocalWriter`

`LocalWriter(source, library, output, reader, mode)`, from `Writer`. Refuses an output inside the
library.

| Method | What it does |
|--------|--------------|
| `write(views, dry_run=True)` | Creates the folder of each track, with the lyrics and the cover |
| `_assert_links_are_possible()` | Fails when the output is in another drive and the mode is `link` |
| `_find_files(tracks)` | The file of each track, by the path or by the ISRC |
| `_write_file(file, target, written, result, dry_run)` | Creates one file, if it doesn't exist. Notes when a different one is there |
| `_is_same_file(file, other)` | The same file, or one with the same size |
| `_extra_files(file)` | The `.lrc` and the `cover.jpg`, also from the folder above |
| `_clean(name)` | A folder name that Windows accepts |

# TIDAL

## `tidal.adapter`

### `TidalAdapter`

From `Adapter`.

| Member | What it does |
|--------|--------------|
| `_client` | The client, created the first time it is used |
| `_create_reader()` | Creates the reader |
| `_create_writer()` | Creates the writer |
| `loose_playlists()` | The ids of the playlists that are in no folder |

## `tidal.auth`

### `TidalAuth`

`TidalAuth(client_id, redirect_uri, token_path)`. Login in the browser, with an authorization code
and PKCE, so no client secret is needed.

| Method | What it does |
|--------|--------------|
| `access_token()` | A valid token. Logs in or renews it when needed |
| `refresh()` | Renews the token, or logs in again when that is refused |
| `_load_token()` | Reads the saved token |
| `_request_token(**data)` | Asks for a token and saves it |
| `_login()` | Opens the login page and exchanges the code for a token |
| `_wait_for_code(url, state)` | Waits for the browser in a local server. Fails if `state` is different |

## `tidal.client`

| Function | What it does |
|----------|--------------|
| `create_client()` | Creates the client with the values of `.env` |

### `TidalClient`

`TidalClient(auth, session=None)`. The requests to the official API. The ones that give many results
go through all the pages.

| Method | What it does |
|--------|--------------|
| `playlists()` | The playlists of the user |
| `loose_playlists()` | Identifiers of the ones in no folder |
| `playlist_items(playlist_id)` | Identifiers of the tracks of a playlist, with their position |
| `saved_albums()` | The albums of the collection, in batches |
| `album_items(album_id)` | Identifiers of the tracks of an album, with disc and number |
| `tracks(ids)` | The tracks, with albums and artists, in batches |
| `tracks_by_isrc(isrcs)` | The tracks with these codes, in batches |
| `search_tracks(query)` | The result of a search |
| `create_playlist(name, description)` | Creates an unlisted playlist and returns its id |
| `change_details(playlist_id, name, description)` | Changes the name and the description |
| `add_tracks(playlist_id, track_ids)` | Adds to the end, in batches of 50 |
| `remove_items(playlist_id, items)` | Takes out these positions, in batches of 50 |
| `_pages(path, params=None)` | Follows the `next` link of each page |
| `_wait_turn()` | Waits for the minimum interval between requests |
| `_request(method, path, **kwargs)` | Makes a request. Renews the token after a 401 and tries again after a 429. After a server error, only a `GET` is repeated |

## `tidal.document`

### `Document`

`Document(document)` is an answer in the JSON:API format. `data` is the main content.

| Method | What it does |
|--------|--------------|
| `related(resource, relationship)` | The included resources that this one refers to |

## `tidal.parser.parser`

`TidalPlaylistParser` and `TidalTrackParser` describe a playlist and a track, as `TidalReader` gives
them.

## `tidal.reader`

### `TidalReader`

`TidalReader(source, client)`, from `ServiceReader`.

| Method | What it does |
|--------|--------------|
| `_raw_containers()` | The playlists, with the id among the other values |
| `_raw_tracks(container_id)` | The tracks, in the order of the playlist |
| `_items_count(raw_container)` | `numberOfItems` |
| `_join(document, track)` | Puts the album, the artists and the position in the track |
| `_get_album_positions(album_id)` | Disc and number of each track of an album. Kept in memory by `_album_positions` |

## `tidal.writer`

### `TidalWriter`

`TidalWriter(target, client, reader)`, from `ServiceWriter`. Descriptions have up to 500 characters.

| Method | What it does |
|--------|--------------|
| `_containers()` | The playlists of the reader |
| `_track_ids(container)` | The ids in the playlist |
| `_find_by_isrc(isrcs)` | The tracks of each code |
| `_search(track)` | Searches by artist and name |
| `_create(name, description)` | Creates a playlist |
| `_change_details(container_id, name, description)` | Changes the details |
| `_add(container_id, track_ids)` | Adds tracks |
| `_replace(container_id, track_ids)` | Adds the new tracks and only then removes the old ones |

## `tidal.albums`

The `python -m tidal.albums` command.

| Function | What it does |
|----------|--------------|
| `downloaded(playlists, library)` | The playlists to listen whose album is already on the computer |
| `main(argv)` | Runs `new` or `downloaded` |

### `Album`

Dataclass of a saved album: `id`, `title`, `artist` and `year`.

| Member | What it does |
|--------|--------------|
| `name` | `Artist/(Year) Title`, as the playlist of the album |

### `SavedAlbums`

`SavedAlbums(client, playlists, library=())`. The albums of the collection.

| Method | What it does |
|--------|--------------|
| `new()` | The ones with no playlist and that aren't in the library |
| `create_playlist(album)` | Creates the playlist and returns how many tracks it has |
| `_title(name)` | The normalized title, without what is between parentheses |
| `_is_handmade(album)` | If a handmade playlist with this title has tracks of the album |
| `_is_owned(album)` | If most of an album of the library is in it, by ISRC |
| `_all()` | All the saved albums |

## `tidal.folders`

The `python -m tidal.folders` command. It only shows where each playlist goes.

| Function | What it does |
|----------|--------------|
| `is_to_listen(playlist)` | If it is an album that wasn't classified yet |
| `folder_of(playlist)` | The folder of a generated playlist, or `None` |
| `file_folders(file, adapter)` | The folders chosen in an organization file, by the id of the playlist |
| `pending_moves(adapter, folders=None)` | The playlists to move, by folder |
| `main(argv)` | Shows them with their links |

# Spotify

## `spotify.adapter`

### `SpotifyAdapter`

From `Adapter`.

| Member | What it does |
|--------|--------------|
| `_client` | The client, created the first time it is used |
| `_create_reader()` | Creates the reader |
| `_create_writer()` | Creates the writer |

## `spotify.client`

| Function | What it does |
|----------|--------------|
| `create_client()` | Creates the `spotipy` client. Forgets a saved login that has expired |

## `spotify.parser.parser`

`SpotifyPlaylistParser` and `SpotifyTrackParser` describe a playlist and a track of the API.

## `spotify.reader`

### `SpotifyReader`

`SpotifyReader(source, client)`, from `ServiceReader`.

| Method | What it does |
|--------|--------------|
| `_raw_containers()` | The playlists of the user |
| `_raw_tracks(container_id)` | The tracks, without podcasts and local files |
| `_items_count(raw_container)` | The total of items |
| `_all_pages(page)` | The items of a page and of the next ones |

## `spotify.writer`

### `SpotifyWriter`

`SpotifyWriter(target, client, reader)`, from `ServiceWriter`. Descriptions have up to 300
characters, and the folders are put in the name.

| Method | What it does |
|--------|--------------|
| `_containers()` | The playlists of the reader |
| `_track_ids(container)` | The ids in the playlist |
| `_find_by_isrc(isrcs)` | One search for each code |
| `_search(track)` | Searches by name and artist |
| `_search_tracks(query, limit=10)` | The tracks of a search |
| `_create(name, description)` | Creates a private playlist |
| `_change_details(container_id, name, description)` | Changes the details |
| `_add(container_id, track_ids)` | Adds in batches of 100 |
| `_replace(container_id, track_ids)` | Replaces with the first 100 and adds the others |

# Organization file

## `file.adapter`

### `FileAdapter`

`FileAdapter(path, genres=None)`, from `Adapter`. Also uses `playlist` as a default index.

| Member | What it does |
|--------|--------------|
| `document` | The file, read the first time it is used |
| `is_partial` | The `partial` of the file |
| `select(views)` | Applies the `Rules` of the file |
| `remember(target, matches, missing)` | Saves the ids that were found and the missing tracks |
| `_create_reader()` | Creates the reader. Fails when the file doesn't exist |
| `_create_writer()` | Creates the writer |

## `file.document`

`FileError` is the error of a file with something wrong. Its message has the lines.

### `Document`

`Document(path)` is the YAML file, or an empty one when it doesn't exist. What the user wrote is kept.

| Member | What it does |
|--------|--------------|
| `save()` | Writes another file and then replaces the original |
| `section(name, parent=None)` | A map of the file, created when it doesn't exist |
| `is_partial` | `True`, unless the file has `partial: false` |
| `organization` | The `organization` of the file |
| `tracks` | The `tracks` of the file |
| `playlists` | The `playlists`, from the root and from `organization` |
| `raw_tracks()` | Each track with its key and its ISRC |
| `_empty()` | The content of a new file |
| `_load()` | Reads and checks the file. Shows up to 20 errors |

## `file.validation`

### `Validator`

`Validator(data)` finds every problem of the file. The errors are pairs with the line and the message.

| Method | What it does |
|--------|--------------|
| `errors()` | All the errors |
| `_organization(organization)` | Checks folders, indexes, names and genres |
| `_genres(parent, key)` | Checks the genre tree |
| `_playlists(parent, tracks)` | Checks the playlists, and if their tracks exist |
| `_track(tracks, key, track)` | Checks a track |
| `_unknown_keys(data, known)` | Finds keys that don't exist, such as one with a typing mistake |
| `_mapping(parent, key)` | Checks and returns a map |
| `_list(parent, key, items=str)` | Checks a list and the type of its items |
| `_items(parent, key)` | The list, or an empty one when it is wrong |
| `_text(data, key, line, owner)` | Checks a required text |
| `_type(data, key, expected, name)` | Checks the type of an optional value |
| `_line(data, key, default=1)` | The line of a key |

## `file.rules`

| Function | What it does |
|----------|--------------|
| `index_of(view)` | The name of the index that made a view |

### `FolderRule`

Dataclass of a folder of the file: `folder`, `index`, and `only` with the main genres.

| Method | What it does |
|--------|--------------|
| `accepts(view)` | If the group goes in this folder. An artist or album needs one track with one of the genres |

### `Rules`

`Rules(organization, is_partial)`.

| Method | What it does |
|--------|--------------|
| `apply(views)` | Gives each group its folder and its names, and leaves out the ones that fit nowhere |

## `file.parser`

`FileTrackParser` describes a track of the file.

## `file.reader`

### `FileReader`

`FileReader(source, document, hierarchy)`, from `Reader`.

| Member | What it does |
|--------|--------------|
| `tracks()` | The tracks of the file |
| `playlists(accepts)` | The accepted playlists of the file |
| `_tracks` | The tracks, created only once |
| `_raw_tracks()` | The raw data of each track, with its ids. Without a number, the order of the file is used |
| `_tag_tree(track)` | The genres, that may have only the name or the whole path |

## `file.writer`

### `KnownTracks`

Finds the key of a track that is already in the file.

| Method | What it does |
|--------|--------------|
| `add(key, isrc, artist, album, title, disc, number)` | Adds a track |
| `find(isrc, artist, album, title, disc, number)` | The key of the track, by the ISRC and album, or by the names and position |
| `_name(*texts)` | The normalized names, as a tuple |
| `_clean(text)` | The normalized text, or the text itself when nothing is left |

### `FileWriter`

`FileWriter(document)`, from `Writer`. The groups aren't written one by one: the file receives the
genres of the tracks and the index that makes them again.

| Method | What it does |
|--------|--------------|
| `write(views, dry_run=True)` | Adds the genres, the tracks and the playlists, and saves at the end |
| `add_ids(track, ids)` | Adds the ids that the track doesn't have. The ones that are there aren't changed |
| `_write_playlist(view, keys, occurrence)` | Creates or updates a playlist |
| `_commented(keys)` | The keys, with the artist and the name in a comment |
| `_add_index(index)` | Adds an index to `indexes`, if no folder uses it |
| `_add_genres(tracks)` | Adds the missing genres to the tree |
| `_add_track(track)` | Adds a track if it isn't there, and returns its key |
| `_new_key(track, isrc)` | The ISRC, or the names when there is none or it is already used |
| `_data(track, isrc)` | The values of a new track, only the ones that aren't the default |
| `_genres(track)` | The names of the genres, or the whole paths when the names aren't enough |
| `_ids(track)` | The known ids, except the paths of the computer |
| `_in_one_line(items)` | A list written as `[a, b]` |
