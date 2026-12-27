from collections.abc import Iterable
from dataclasses import dataclass
import copy


__all__ = (
    'TagTree',
)


class TagTreeNode:
    def __init__(self, tag, *children: 'TagTreeNode'):
        self.tag = tag
        self.children = {child.tag: child for child in children}

    def add_child(self, child: 'TagTreeNode'):
        self.children[child.tag] = child

    def find_child(self, child_tag: str) -> 'TagTreeNode | None':
        return self.children.get(child_tag, None)

    def remove_child(self, child: 'TagTreeNode') -> 'TagTreeNode | None':
        return self.children.pop(child.tag, None)

    def __or__(self, other: 'TagTreeNode') -> 'TagTreeNode':
        union = TagTreeNode(self.tag)
        for child_tag in self.children.keys() | other.children.keys():
            if child_tag not in self.children:
                union.add_child(copy.deepcopy(other.children[child_tag]))
            elif child_tag not in other.children:
                union.add_child(copy.deepcopy(self.children[child_tag]))
            else:
                union.add_child(self.children[child_tag] | other.children[child_tag])
        return union

    def __and__(self, other: 'TagTreeNode') -> 'TagTreeNode':
        intersection = TagTreeNode(self.tag)
        for child_tag in self.children.keys() & other.children.keys():
            intersection.add_child(self.children[child_tag] & other.children[child_tag])
        return intersection

    def __str__(self) -> str:
        return (
            self.tag
            + (
                f"{{{','.join(str(child) for child in self.children.values())}}}"
                if self.children else
                ""
            )
        )

    def __bool__(self):
        return bool(self.children)

    def __eq__(self, other):
        return self.tag == other.tag and self.children == other.children


class TagTree:
    @dataclass(frozen=True)
    class _Reference:
        reference_path: tuple[str, ...]
        path: tuple[str, ...]

        @property
        def reference(self) -> str:
            return f"&{'/'.join(self.reference_path)}"

    @classmethod
    def _base_dict(cls, representation: str) -> dict[str, dict]:
        if not representation:
            return {}

        base_dict = {}
        depth = 0
        last_split = 0

        parts = []

        for i, char in enumerate(representation):
            if char == '{':
                depth += 1
            elif char == '}':
                depth -= 1

            if not depth and char == ',':
                parts.append(representation[last_split:i])
                last_split = i + 1

        parts.append(representation[last_split:])

        for r in parts:
            tags = r.split('{', 1)
            if len(tags) == 1:
                base_dict[tags[0]] = {}
                continue
            tags[-1] = tags[-1].removesuffix('}')
            base_dict[tags[0]] = cls._base_dict(tags[1])

        return base_dict

    @classmethod
    def _base_create_from_dict(
            cls, root: TagTreeNode, base_dict: dict[str, dict]) -> TagTreeNode:
        for key, value in base_dict.items():
            key_node = TagTreeNode(key)
            root.add_child(cls._base_create_from_dict(key_node, value))

        return root

    @classmethod
    def _find_reference_targets(cls, base_dict: dict[str, dict]) -> list[list[str]]:
        refs = []

        for key, value in base_dict.items():
            if key.startswith('&'):
                refs.append([key.removeprefix('&')])
                continue
            inner_refs = cls._find_reference_targets(value)
            for ref in inner_refs:
                ref.append(key)
                refs.append(ref)

        return refs

    @classmethod
    def _parse_reference_targets(
            cls, reference_targets: list[list[str]]) -> set[_Reference]:
        return {
            cls._Reference(
                reference_path=tuple(reference_target[0].split('/')),
                path=tuple(reference_target[:0:-1]),
            )
            for reference_target in reference_targets
        }

    def _replace_by_reference(self, reference: _Reference):
        if (
                (path := self.find(reference.path)) is None
                or (reference_path := self.find(reference.reference_path)) is None
        ):
            return
        path.add_child(reference_path)
        if path.find_child(reference.reference) is None:
            return
        self.remove(reference.path + (reference.reference,))

    def _replace_by_references(self):
        for reference in self._references:
            self._replace_by_reference(reference)

    def _replace_to_reference(self, reference: _Reference):
        if (path := self.find(reference.path)) is None:
            return
        if (child := path.find_child(reference.reference_path[-1])) is not None:
            path.remove_child(child)
        path.add_child(TagTreeNode(reference.reference))

    def _replace_to_references(self):
        for reference in self._references:
            self._replace_to_reference(reference)

    def __init__(self, representation: str):
        base_dict = self._base_dict(representation)
        self._references = self._parse_reference_targets(
            self._find_reference_targets(base_dict)
        )
        self.root = self._base_create_from_dict(TagTreeNode("tags"), base_dict)
        self._replace_by_references()

    @classmethod
    def from_paths(cls, paths: Iterable[tuple[str, ...]]) -> 'TagTree':
        tree = cls("")
        for path in paths:
            node = tree.root
            for tag in path:
                if node.find_child(tag) is None:
                    node.add_child(TagTreeNode(tag))
                node = node.find_child(tag)
        return tree

    def paths(self, leaves_only: bool = False) -> list[tuple[str, ...]]:
        return self._paths(self.root, (), leaves_only)

    @classmethod
    def _paths(
            cls, root: TagTreeNode, path: tuple[str, ...], leaves_only: bool
    ) -> list[tuple[str, ...]]:
        paths = []
        for tag, child in root.children.items():
            child_path = path + (tag,)
            if not (leaves_only and child):
                paths.append(child_path)
            paths.extend(cls._paths(child, child_path, leaves_only))
        return paths

    def find(self, path: tuple, root: TagTreeNode = None) -> TagTreeNode | None:
        root = root if root is not None else self.root
        if not path:
            return root

        if (node := root.find_child(path[0])) is not None:
            return self.find(path[1:], node)
        return None

    def remove(self, path: tuple) -> TagTreeNode | None:
        del_target = path[-1]
        del_root_node = self.find(path[:-1])
        return del_root_node.remove_child(del_root_node.find_child(del_target))

    def add_reference(self, path: tuple, reference_path: tuple):
        self.find(path).add_child(self.find(reference_path))

    def drop_references(self):
        self._references = set()

    def normalized(self):
        self._replace_to_references()
        self._replace_by_references()
        return self

    def __or__(self, other: 'TagTree') -> 'TagTree':
        union = copy.deepcopy(self)
        union.root |= other.root
        union._references |= other._references
        return union.normalized()

    def __and__(self, other: 'TagTree') -> 'TagTree':
        intersection = copy.deepcopy(self)
        intersection.root &= other.root
        intersection._references &= other._references
        return intersection.normalized()

    def to_raw_string(self) -> str:
        return str(self.root)[len(self.root.tag) + 1:-1]

    def __str__(self):
        self_copy = copy.deepcopy(self)
        self_copy._replace_to_references()
        return self_copy.to_raw_string()

    def __repr__(self):
        return str(self)

    def __bool__(self):
        return bool(self.root)

    def __eq__(self, other):
        return self.root == other.root
