def is_latin_square(square):
    if not isinstance(square, list) or not square:
        return False

    order = len(square)
    symbols = set(range(1, order + 1))

    for row in square:
        if not isinstance(row, list) or len(row) != order:
            return False
        for value in row:
            if type(value) is not int:
                return False
        # Each row needs every number from 1 to order.
        if set(row) != symbols:
            return False

    for column_index in range(order):
        column_values = set()
        for row in square:
            column_values.add(row[column_index])
        if column_values != symbols:
            return False

    return True


def generate_latin_squares(order):
    if type(order) is not int or order < 1:
        raise ValueError("Order must be a positive integer.")

    square = []
    for _ in range(order):
        square.append([0] * order)
    completed_squares = []

    def fill_cell(row_index, column_index):
        if row_index == order:
            # Save a copy because we reuse square for the next result.
            saved_square = []
            for row in square:
                saved_square.append(row.copy())
            completed_squares.append(saved_square)
            return

        next_row = row_index
        next_column = column_index + 1
        if next_column == order:
            next_row += 1
            next_column = 0

        # A number is taken if it is already in this row or column.
        used_symbols = set(square[row_index])
        for row in square:
            used_symbols.add(row[column_index])

        for symbol in range(1, order + 1):
            if symbol not in used_symbols:
                square[row_index][column_index] = symbol
                fill_cell(next_row, next_column)
                # Clear this spot before trying another number.
                square[row_index][column_index] = 0

    fill_cell(0, 0)
    return completed_squares


def display_square(square):
    for row in square:
        print(*row)
