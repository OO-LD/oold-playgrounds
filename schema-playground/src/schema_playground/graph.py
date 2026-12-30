"""Turning a graph into something vis-network can draw.

Only relations between resources become edges. A literal is a property *of* a node, not a
thing in its own right, so drawing it as a node would double the size of the picture and bury
the structure the view exists to show; literals are collected into the node's tooltip instead.
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Any

_SPLIT_ON = ("#", "/")


def shorten(iri: str) -> str:
    """The last meaningful segment of an IRI, for a label that fits in a node."""
    text = iri.rstrip("/")
    for separator in _SPLIT_ON:
        if separator in text:
            candidate = text.rsplit(separator, 1)[-1]
            if candidate:
                return candidate
    return text


def _parse(nquads: str) -> Any:
    from rdflib import Dataset

    dataset = Dataset()
    dataset.parse(data=nquads, format="nquads")
    return dataset


def predicates(nquads: str) -> list[str]:
    """Every predicate IRI in the graph, sorted: what the property filter offers."""
    if not (nquads or "").strip():
        return []
    dataset = _parse(nquads)
    return sorted({str(predicate) for graph in dataset.graphs() for _s, predicate, _o in graph})


def predicate_labels(iris: list[str]) -> dict[str, str]:
    """``{label: iri}`` for a selector. The short name, qualified by its namespace only where
    two predicates share it (``isPartOf`` from schema.org and from Dublin Core)."""
    counts: dict[str, int] = {}
    for iri in iris:
        counts[shorten(iri)] = counts.get(shorten(iri), 0) + 1
    labels: dict[str, str] = {}
    for iri in iris:
        short = shorten(iri)
        labels[short if counts[short] == 1 else f"{short} ({iri[: -len(short)]})"] = iri
    return labels


def graph_data(nquads: str, hidden: Iterable[str] = ()) -> dict[str, list[dict[str, Any]]]:
    """``{"nodes": [...], "edges": [...]}`` for :class:`panelini.panels.visnetwork.VisNetwork`.

    Predicates in ``hidden`` are left out, as edges and as tooltip lines. A resource reached
    only through a hidden edge is left out with it, so hiding ``license`` does not leave the
    licence IRI floating on its own.
    """
    if not (nquads or "").strip():
        return {"nodes": [], "edges": []}

    from rdflib import Literal, URIRef

    dataset = _parse(nquads)
    skip = set(hidden)

    literals: dict[str, list[str]] = {}
    resources: set[str] = set()
    edges: list[dict[str, Any]] = []

    for graph in dataset.graphs():
        for subject, predicate, obj in graph:
            source = str(subject)
            resources.add(source)
            if str(predicate) in skip:
                continue
            if isinstance(obj, Literal):
                literals.setdefault(source, []).append(f"{shorten(str(predicate))}: {obj}")
            elif isinstance(obj, URIRef) or hasattr(obj, "n3"):
                target = str(obj)
                resources.add(target)
                edges.append({
                    "from": source,
                    "to": target,
                    "label": shorten(str(predicate)),
                    "arrows": "to",
                    "title": str(predicate),
                })

    nodes = []
    for iri in sorted(resources):
        detail = literals.get(iri, [])
        nodes.append({
            "id": iri,
            "label": shorten(iri),
            "title": "\n".join([iri, *detail]),
            "shape": "box" if detail else "ellipse",
        })
    return {"nodes": nodes, "edges": edges}
