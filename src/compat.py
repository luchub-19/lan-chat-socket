"""Composition root: builds the services and publishes them under flat names.

UI/ and the tests use `import chat`, `import state`, and so on. Registering the
objects in `sys.modules` keeps those imports working without editing UI/.
Delete this file's aliasing once UI/ imports from the packages directly.
"""

import sys
from typing import Any

from core import config, framing, protocol
from core.state import state
from network.chat import ChatService
from network.discovery import DiscoveryService
from network.filetransfer import FileTransferService
from persistence import bootstrap, localstore, notify, settings, storage

discovery = DiscoveryService(state)
filetransfer = FileTransferService(state)
chat = ChatService(state, filetransfer)

_aliases: dict[str, Any] = dict(
    config=config, framing=framing, protocol=protocol, state=state,
    discovery=discovery, filetransfer=filetransfer, chat=chat,
    bootstrap=bootstrap, localstore=localstore, notify=notify,
    settings=settings, storage=storage,
)
sys.modules.update(_aliases)

# The UI imports the names above, so it can only be loaded after them.
from UI import ui  # noqa: E402

discovery.view = filetransfer.view = chat.view = ui
