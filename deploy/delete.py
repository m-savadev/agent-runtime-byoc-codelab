"""Deletes the agent named in agent_resource_name.txt (and its sessions)."""

from common import NAME_FILE, client, load_env


def main() -> None:
    load_env()
    if not NAME_FILE.exists():
        print("No agent_resource_name.txt: nothing deployed with the SDK from this folder.")
        return
    name = NAME_FILE.read_text().strip()
    print(f"Deleting {name} ...")
    try:
        client().agent_engines.delete(name=name, force=True)  # force also removes sessions
    except Exception as exc:  # already gone, or no permission
        if "404" in str(exc) or "NOT_FOUND" in str(exc):
            print("Already deleted.")
        else:
            raise
    NAME_FILE.unlink()
    print("✓ Agent deleted")


if __name__ == "__main__":
    main()
