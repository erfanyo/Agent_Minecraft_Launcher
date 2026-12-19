from launcher_app.ai.chat_view import ChatView
from launcher_app.ui.task_tabs import EmbeddedTaskTabs


class ChatWorkspace(ChatView):
    """Single Quick surface for the floating chat, task pages and confirmation card."""

    def __init__(self):
        super().__init__(window_chrome=True)
        self.tasks = EmbeddedTaskTabs(self)
        self.rootObject().showTasksChanged.connect(self.tasks.place_widget)

    def create_log_page(self, maximum_lines=20000):
        """Create the persistent launcher log inside this Quick scene."""
        return self.tasks.create_log(maximum_lines)
