"""Spatial indexes used by RACE.

SpatialHash is the primary index used by the SFM simulation.  QuadTree is
kept as a backwards-compatible adapter for older tests and callers that
imported the previous public class name.
"""
from collections import defaultdict
import math


class SpatialHash:
    """Uniform spatial hash for efficient local pedestrian queries."""

    def __init__(self, cell_size=1.5):
        self.cell_size = max(float(cell_size), 1e-6)
        self._cells = defaultdict(list)

    @staticmethod
    def _position(item):
        """Return an item's (x, y), accepting agents or coordinate pairs."""
        if hasattr(item, "position"):
            pos = item.position
        else:
            pos = item
        return float(pos[0]), float(pos[1])

    def _key(self, x, y):
        return (
            math.floor(float(x) / self.cell_size),
            math.floor(float(y) / self.cell_size),
        )

    def clear(self):
        self._cells.clear()

    def rebuild(self, agents):
        self.clear()
        for agent in agents:
            if getattr(agent, "state", None) == "evacuated":
                continue
            x, y = self._position(agent)
            self._cells[self._key(x, y)].append(agent)

    def insert(self, item):
        """Insert one agent or coordinate pair."""
        x, y = self._position(item)
        self._cells[self._key(x, y)].append(item)
        return True

    def query_radius(self, x, y=None, radius=None):
        """Return only items whose positions are within the exact radius.

        Supports query_radius(x, y, radius) and
        query_radius((x, y), radius).
        """
        if radius is None:
            if y is None:
                raise TypeError("query_radius requires x, y and radius")
            point, radius = x, y
            x, y = point[0], point[1]

        x, y, radius = float(x), float(y), max(0.0, float(radius))
        radius_sq = radius * radius
        candidates = self.query(x, y, radius)
        found = []
        for item in candidates:
            px, py = self._position(item)
            if (px - x) ** 2 + (py - y) ** 2 <= radius_sq:
                found.append(item)
        return found

    def query(self, x, y=None, radius=None):
        """Return candidates near (x, y).

        Supports query(x, y, radius) and query((x, y), radius) forms.
        Results are candidates from intersecting cells; callers needing an
        exact circular radius should apply their own distance check.
        """
        if radius is None:
            # query((x, y), radius)
            if y is None:
                raise TypeError("query requires x, y and radius")
            point, radius = x, y
            x, y = point[0], point[1]
        cx, cy = self._key(x, y)
        span = int(math.ceil(float(radius) / self.cell_size))
        found = []
        for ix in range(cx - span, cx + span + 1):
            for iy in range(cy - span, cy + span + 1):
                found.extend(self._cells.get((ix, iy), ()))
        return found


class QuadTree(SpatialHash):
    """Compatibility name for older RACE callers.

    The current simulation uses SpatialHash. This adapter preserves the
    commonly used QuadTree operations (clear, insert, rebuild, query) while
    routing them through the same uniform-grid implementation.
    """

    def __init__(self, *args, **kwargs):
        # Older versions may pass a boundary and capacity. Those parameters
        # are accepted for compatibility; cell_size controls this index.
        cell_size = kwargs.pop("cell_size", 1.5)
        if kwargs:
            # Ignore legacy tuning arguments such as capacity/max_depth.
            kwargs.clear()
        initial_items = None
        if args:
            # Numeric first argument is a cell size; an iterable is the
            # legacy initial-agent collection (e.g. QuadTree(agents, bounds=...)).
            if isinstance(args[0], (int, float)):
                cell_size = args[0]
            else:
                initial_items = args[0]
        super().__init__(cell_size=cell_size)
        if initial_items is not None:
            self.rebuild(initial_items)

    def query_range(self, x, y=None, radius=None):
        """Alias for query, retained for older call sites."""
        return self.query(x, y, radius)
