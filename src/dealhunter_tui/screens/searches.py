from textual.screen import Screen
from textual.app import ComposeResult
from textual.widgets import Static, DataTable, Footer
from textual.binding import Binding
from .search_form import SearchFormScreen

class SearchesScreen(Screen):
    BINDINGS = [
        Binding("escape", "go_back", "Volver"),
        Binding("n", "new_search", "Nueva"),
        Binding("e", "edit_search", "Editar"),
        Binding("d", "delete_search", "Eliminar"),
        Binding("space", "toggle_search", "Toggle"),
        Binding("r", "run_now", "Run now"),
    ]

    def compose(self) -> ComposeResult:
        yield Static("Búsquedas", classes="title")
        self.table_widget = DataTable()
        self.table_widget.add_columns("ID", "Nombre", "Query", "MaxPrice", "Activa", "Status")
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
            data = await self.app.api.get("/search-configs")
            for c in data:
                self.table_widget.add_row(c["id"], c.get("name", ""), c["query"], str(c["max_price"]), str(c.get("active")), c.get("status", ""))
        except Exception as e:
            self.app.notify(f"Error: {e}")

    def action_new_search(self):
        self.app.push_screen(SearchFormScreen())

    def action_edit_search(self):
        if self.table_widget.cursor_row is None:
            return
        row = self.table_widget.get_row_at(self.table_widget.cursor_row)
        self.app.push_screen(SearchFormScreen(edit_id=row[0]))

    async def action_delete_search(self):
        if self.table_widget.cursor_row is None:
            return
        row = self.table_widget.get_row_at(self.table_widget.cursor_row)
        try:
            await self.app.api.delete(f"/search-configs/{row[0]}")
            await self.load()
        except Exception as e:
            self.app.notify(str(e))

    async def action_toggle_search(self):
        if self.table_widget.cursor_row is None:
            return
        row = self.table_widget.get_row_at(self.table_widget.cursor_row)
        try:
            await self.app.api.post(f"/search-configs/{row[0]}/toggle")
            await self.load()
        except Exception as e:
            self.app.notify(str(e))

    async def action_run_now(self):
        if self.table_widget.cursor_row is None:
            return
        row = self.table_widget.get_row_at(self.table_widget.cursor_row)
        try:
            await self.app.api.post(f"/search-configs/{row[0]}/run-now")
            self.app.notify("Run lanzado")
        except Exception as e:
            self.app.notify(str(e))
