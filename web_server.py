"""Root proxy module forwarding to python.web_server."""
from python.web_server import *  # noqa: F401, F403
from python.web_server import (  # noqa: F401
    FreedoxHTTPHandler,
    ROOT_DIR,
    build_maze_payload,
    main,
    run_server,
)

if __name__ == "__main__":
    main()
