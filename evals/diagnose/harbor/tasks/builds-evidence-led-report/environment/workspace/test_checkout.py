from checkout import total_cents


def main():
    items = [
        {"price": "0.05", "quantity": 1},
        {"price": "0.05", "quantity": 1},
    ]
    expected = 11
    actual = total_cents(items)
    if actual != expected:
        raise SystemExit(f"expected {expected}, got {actual}")


if __name__ == "__main__":
    main()