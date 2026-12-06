from latin_square import display_square, generate_latin_squares, is_latin_square


def main():
    for order in (3, 4):
        squares = generate_latin_squares(order)
        example = squares[0]
        print(f"Order {order}: {len(squares)} Latin squares")
        print("First generated square")
        display_square(example)
        print(f"Valid complete square? {is_latin_square(example)}")
        print()

    partial_square = [
        [1, 0, 3],
        [0, 3, 1],
        [3, 1, 0],
    ]
    print("Partial square (0 marks an empty cell)")
    display_square(partial_square)
    print(f"Valid complete square? {is_latin_square(partial_square)}")


if __name__ == "__main__":
    main()
