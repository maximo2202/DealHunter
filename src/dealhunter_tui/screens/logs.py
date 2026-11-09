from textual.screen import Screen
from textual.app import ComposeResult
from textual.widgets import Static, Footer
from textual.binding import Binding

class LogsScreen(Screen):
    BINDINGS = [Binding("escape", "go_back", "Volver")]

    def compose(self) -> ComposeResult:
        yield Static("Logs", classes="title")
        self.info_widget = Static("")
        yield self.info_widget
        yield Footer()

    def action_go_back(self):
        if len(self.app.screen_stack) > 1:
            self.app.pop_screen()

    async def on_mount(self):
        try:
            data = await self.app.api.get("/logs?lines=50")
            self.info_widget.update("\n".join(data.get("lines", [])))
        except Exception as e:
            self.info_widget.update(str(e))
