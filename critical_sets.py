from latin_square import _complete_square, is_latin_square


def _is_valid_partial_square(partial_square):
    if not isinstance(partial_square, list) or not partial_square:
        return False

    order = len(partial_square)
    columns = []
    for _ in range(order):
        columns.append(set())

    for row in partial_square:
        if not isinstance(row, list) or len(row) != order:
            return False

        row_values = set()
        for column_index in range(order):
            value = row[column_index]
            if type(value) is not int or value < 0 or value > order:
                return False
            if value == 0:
                continue

            # The starting clues cannot repeat in a row or column.
            if value in row_values or value in columns[column_index]:
                return False
            row_values.add(value)
            columns[column_index].add(value)

    return True


def find_completions(partial_square):
    if not _is_valid_partial_square(partial_square):
        return []
    return _complete_square(partial_square)


def has_unique_completion(partial_square):
    if not _is_valid_partial_square(partial_square):
        return False

    # Two completions are enough to show that the answer is not unique.
    completions = _complete_square(partial_square, limit=2)
    return len(completions) == 1


def is_defining_set(partial_square, target_square):
    if not is_latin_square(target_square):
        return False
    if not _is_valid_partial_square(partial_square):
        return False

    completions = _complete_square(partial_square, limit=2)
    return completions == [target_square]


def is_critical_set(partial_square, target_square):
    return is_defining_set(partial_square, target_square) and not _removable_clues(
        partial_square
    )


def find_removable_clues(partial_square):
    # A legal move must start and end with a uniquely completable square.
    if not has_unique_completion(partial_square):
        return []
    return _removable_clues(partial_square)


def _removable_clues(partial_square):
    removable_clues = []
    square = []
    for row in partial_square:
        square.append(row.copy())

    for row_index in range(len(square)):
        for column_index in range(len(square)):
            clue = square[row_index][column_index]
            if clue == 0:
                continue

            square[row_index][column_index] = 0
            if has_unique_completion(square):
                removable_clues.append((row_index, column_index))
            # Restore the clue so each test removes just one clue.
            square[row_index][column_index] = clue

    return removable_clues
