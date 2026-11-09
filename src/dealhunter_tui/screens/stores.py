from textual.screen import Screen
from textual.app import ComposeResult
from textual.widgets import Static, DataTable, Footer
from textual.binding import Binding
from .store_form import StoreFormScreen

class StoresScreen(Screen):
    BINDINGS = [
        Binding("escape", "go_back", "Volver"),
        Binding("n", "new_store", "Nueva tienda"),
        Binding("d", "delete_store", "Eliminar"),
    ]

    def compose(self) -> ComposeResult:
        yield Static("Tiendas", classes="title")
        self.table_widget = DataTable()
        self.table_widget.add_columns("ID", "Nombre", "Tipo", "Dominio", "Activa")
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
            data = await self.app.api.get("/stores")
            for s in data:
                self.table_widget.add_row(s["id"], s["name"], s["type"], s["domain"], str(s["active"]))
        except Exception as e:
            self.app.notify(str(e))

    def action_new_store(self):
        self.app.push_screen(StoreFormScreen())

    async def action_delete_store(self):
        if self.table_widget.cursor_row is None:
            return
        row = self.table_widget.get_row_at(self.table_widget.cursor_row)
        try:
            await self.app.api.delete(f"/stores/{row[0]}")
            await self.load()
        except Exception as e:
            self.app.notify(str(e))
