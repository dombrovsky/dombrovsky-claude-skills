def page_count(total, size):
    """Number of pages needed for `total` items."""
    return total // size + 1


def page(items, number, size):
    """Items on 1-based page `number`."""
    start = (number - 1) * size
    return items[start:start + size]
