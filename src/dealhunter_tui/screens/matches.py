from textual.screen import Screen
from textual.app import ComposeResult
from textual.widgets import Static, DataTable, Footer
from textual.binding import Binding

class MatchesScreen(Screen):
    BINDINGS = [Binding("escape", "go_back", "Volver")]

    def compose(self) -> ComposeResult:
        yield Static("Matches recientes", classes="title")
        self.table_widget = DataTable()
        self.table_widget.add_columns("Config", "Tienda", "Título", "Precio", "Notif", "Fecha")
        yield self.table_widget
        yield Footer()

    def action_go_back(self):
        if len(self.app.screen_stack) > 1:
            self.app.pop_screen()

    async def on_mount(self):
        await self.load()

    async def load(self):
        self.table_widget.clear()
        try:
            data = await self.app.api.get("/matches?limit=50")
            for m in data:
                self.table_widget.add_row(m.get("search_config_id", ""), m.get("store_id", ""), m.get("title", "")[:40], str(m.get("price_cents", 0)), str(m.get("notified")), str(m.get("matched_at", ""))[:19])
        except Exception as e:
            self.app.notify(str(e))
