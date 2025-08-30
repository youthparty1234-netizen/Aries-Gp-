def read_bible():
    try:
        with open("bible.txt", "r") as f:
            content = f.read()
            print("Reading first 500 characters of Bible:")
            print(content[:500])
    except FileNotFoundError:
        print("Bible file not found!")