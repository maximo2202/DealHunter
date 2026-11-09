from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Container, Horizontal, Vertical
from textual.widgets import Header, Footer, Static, Button, DataTable, Input, Label, Select, TextArea
from textual.screen import Screen
from .api_client import ApiClient

class DealHunterApp(App):
    CSS = """
    Screen { padding: 1; }
    .title { text-style: bold; color: #2563eb; }
    DataTable { height: 1fr; }
    """
    BINDINGS = [
        Binding("1", "show_dashboard", "Dashboard"),
        Binding("2", "show_searches", "Búsquedas"),
        Binding("3", "show_matches", "Matches"),
        Binding("4", "show_stores", "Tiendas"),
        Binding("5", "show_stats", "Stats"),
        Binding("6", "show_logs", "Logs"),
        Binding("7", "show_settings", "Settings"),
        Binding("q", "quit", "Salir"),
    ]

    def on_mount(self):
        self.api = ApiClient()
        self.push_screen(DashboardScreen())

    async def on_unmount(self):
        await self.api.close()

    def action_show_dashboard(self):
        self.switch_screen(DashboardScreen())

    def action_show_searches(self):
        self.switch_screen(SearchesScreen())

    def action_show_matches(self):
        self.switch_screen(MatchesScreen())

    def action_show_stores(self):
        self.switch_screen(StoresScreen())

    def action_show_stats(self):
        self.switch_screen(StatsScreen())

    def action_show_logs(self):
        self.switch_screen(LogsScreen())

    def action_show_settings(self):
        self.switch_screen(SettingsScreen())

from .screens.dashboard import DashboardScreen
from .screens.searches import SearchesScreen
from .screens.matches import MatchesScreen
from .screens.stores import StoresScreen
from .screens.stats import StatsScreen
from .screens.logs import LogsScreen
from .screens.settings import SettingsScreen

def main():
    DealHunterApp().run()

if __name__ == "__main__":
    main()
