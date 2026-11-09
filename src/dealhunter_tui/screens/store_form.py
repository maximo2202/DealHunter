from textual.screen import Screen
from textual.app import ComposeResult
from textual.widgets import Static, Input, Button, Label, Footer
from textual.binding import Binding

class StoreFormScreen(Screen):
    BINDINGS = [Binding("escape", "go_back", "Volver")]

    def compose(self) -> ComposeResult:
        yield Static("Nueva Tienda", classes="title")
        yield Label("Nombre"); self.name_input = Input(); yield self.name_input
        yield Label("Tipo (tiendanube/shopify/woocommerce/generic_jsonld)"); self.type = Input(value="tiendanube"); yield self.type
        yield Label("Dominio"); self.domain = Input(); yield self.domain
        yield Label("Base URL"); self.base = Input(); yield self.base
        yield Button("Guardar", id="save"); yield Button("Cancelar", id="cancel")
        yield Footer()

    def action_go_back(self):
        if len(self.app.screen_stack) > 1:
            self.app.pop_screen()

    async def on_button_pressed(self, event):
        if event.button.id == "cancel":
            self.app.pop_screen(); return
        if event.button.id == "save":
            payload = {"name": self.name_input.value, "type": self.type.value, "domain": self.domain.value, "base_url": self.base.value or f"https://{self.domain.value}"}
            try:
                await self.app.api.post("/stores", json=payload)
                self.app.pop_screen()
            except Exception as e:
                self.app.notify(str(e))
