import sys
import time

from pinecone import Pinecone

from src.retrievagent_agentic_rag_copilot.core.config import get_settings

settings = get_settings()


def delete_everything(force: bool = False) -> None:
    if not settings.pinecone_api_key:
        raise RuntimeError("PINECONE_API_KEY is missing")

    pc = Pinecone(api_key=settings.pinecone_api_key)
    name = settings.pinecone_index_name
    names = [x["name"] for x in pc.list_indexes()]

    if name not in names:
        print(f"Index '{name}' does not exist. Nothing to delete.")
        return

    if not force:
        answer = input(
            f"This deletes the whole Pinecone index '{name}' and all vectors in it. "
            "Type 'yes' to continue: "
        )
        if answer.strip().lower() != "yes":
            print("Cancelled.")
            return

    # Deleting the index removes every vector in every namespace.
    pc.delete_index(name=name)

    while name in [x["name"] for x in pc.list_indexes()]:
        time.sleep(1)

    print(f"Deleted Pinecone index '{name}'. All vectors are gone.")


if __name__ == "__main__":
    delete_everything(force="--yes" in sys.argv)
