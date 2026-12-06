"""Hit-test the rounded paths of a stroke and an eraser gesture."""


def touches(stroke, points, width):
    stroke_points = stroke["points"]
    reach = (stroke["width"] + width) / 2  # Sum of the two brush radii.
    left, top, right, bottom = _bounds(stroke_points)
    x_min, y_min, x_max, y_max = _bounds(points)
    if x_max + reach < left or right + reach < x_min:
        return False
    if y_max + reach < top or bottom + reach < y_min:
        return False

    reach_sq = reach * reach
    stroke_segments = tuple(_segments(stroke_points))
    return any(
        _segment_distance_sq(a, b, c, d) <= reach_sq
        for a, b in _segments(points)
        for c, d in stroke_segments
    )


def _bounds(points):
    xs, ys = zip(*points)
    return min(xs), min(ys), max(xs), max(ys)


def _segments(points):
    if len(points) == 1:  # A click is a segment with coincident endpoints.
        return [(points[0], points[0])]
    return zip(points, points[1:])


def _side(a, b, point):
    return (b[0] - a[0]) * (point[1] - a[1]) - (b[1] - a[1]) * (point[0] - a[0])


def _segment_distance_sq(a, b, c, d):
    # Crossing lines have zero distance. Otherwise a closest point is an endpoint
    # of at least one segment; that also covers touching or overlapping endpoints.
    if _side(a, b, c) * _side(a, b, d) < 0 and _side(c, d, a) * _side(c, d, b) < 0:
        return 0
    return min(
        _point_distance_sq(a, c, d),
        _point_distance_sq(b, c, d),
        _point_distance_sq(c, a, b),
        _point_distance_sq(d, a, b),
    )


def _point_distance_sq(point, start, end):
    dx, dy = end[0] - start[0], end[1] - start[1]
    x, y = point[0] - start[0], point[1] - start[1]
    length_sq = dx * dx + dy * dy
    if length_sq:
        fraction = (x * dx + y * dy) / length_sq
        fraction = max(0, min(1, fraction))  # Nearest point must be on the segment.
        x -= fraction * dx
        y -= fraction * dy
    return x * x + y * y
