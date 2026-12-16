
def main():
    limit = int(os.environ.get("DOC_LIMIT", "10000"))
    index = setup_data.INDEX

    def path(name):
        return os.path.join(index, name)

    with tempfile.TemporaryDirectory() as temp:
        setup_data.build(make_questions(temp, limit), index)

        try:
            archive = os.path.join(temp, "glove.zip")
            download(GLOVE_URL, archive)
            trimmed = os.path.join(temp, "glove.txt")

            with zipfile.ZipFile(archive) as z, z.open(GLOVE_FILE) as raw:
                trim_glove(
                    io.TextIOWrapper(raw, encoding="utf-8"),
                    set(Lexicon.load(path("lexicon.txt")).words),
                    trimmed
                )

            build_semantic_index.build(
                trimmed,
                path("lexicon.txt"),
                path("forward_index.txt"),
                path("semantic")
            )

        except Exception as e:
            print(f"WARNING: GloVe download or semantic indexing failed: {e}")
            print("Continuing with keyword search only.")
