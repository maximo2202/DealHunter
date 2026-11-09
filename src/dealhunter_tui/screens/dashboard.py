from textual.screen import Screen
from textual.app import ComposeResult
from textual.widgets import Static, Footer
from textual.binding import Binding

class DashboardScreen(Screen):
    BINDINGS = [Binding("escape", "go_back", "Volver")]

    def compose(self) -> ComposeResult:
        yield Static("DealHunter Pro - Dashboard", classes="title")
        self.info_widget = Static("Cargando...")
        yield self.info_widget
        yield Static("Teclas: 1 Dashboard 2 Búsquedas 3 Matches 4 Tiendas 5 Stats 6 Logs 7 Settings | q Salir")
        yield Footer()

    def action_go_back(self):
        if len(self.app.screen_stack) > 1:
            self.app.pop_screen()

    async def on_mount(self):
        self.set_interval(5, self.refresh_stats)
        await self.refresh_stats()

    async def refresh_stats(self):
        try:
            data = await self.app.api.get("/stats")
            self.info_widget.update(
                f"Productos: {data['total_products']} | Matches: {data['total_matches']} | Tiendas: {data['total_stores']} | Configs: {data['active_configs']}/{data['total_configs']} | Runs: {data['total_runs']}"
            )
        except Exception as e:
            self.info_widget.update(str(e))
