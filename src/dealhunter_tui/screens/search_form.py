from textual.screen import Screen
from textual.app import ComposeResult
from textual.widgets import Static, Input, Button, Label, Footer
from textual.binding import Binding

class SearchFormScreen(Screen):
    BINDINGS = [Binding("escape", "go_back", "Volver")]
    def __init__(self, edit_id=None):
        super().__init__()
        self.edit_id = edit_id

    def compose(self) -> ComposeResult:
        yield Static("Nueva/Editar Búsqueda", classes="title")
        yield Label("Nombre")
        self.name_input = Input(id="name")
        yield self.name_input
        yield Label("Query")
        self.query_input = Input(id="query")
        yield self.query_input
        yield Label("Max price (pesos)")
        self.max_price_input = Input(id="max_price", value="120000")
        yield self.max_price_input
        yield Label("Sinónimos (coma)")
        self.syn_input = Input(id="syn")
        yield self.syn_input
        yield Label("Excluir (coma)")
        self.exc_input = Input(id="exc")
        yield self.exc_input
        yield Label("Cron")
        self.cron_input = Input(id="cron", value="0 10,14,20 * * *")
        yield self.cron_input
        yield Button("Guardar", id="save")
        yield Button("Cancelar", id="cancel")
        yield Footer()

    def action_go_back(self):
        if len(self.app.screen_stack) > 1:
            self.app.pop_screen()

    async def on_mount(self):
        if self.edit_id:
            try:
                data = await self.app.api.get(f"/search-configs/{self.edit_id}")
                self.name_input.value = data.get("name", "")
                self.query_input.value = data.get("query", "")
                self.max_price_input.value = str(int(data.get("max_price", 0) / 100))
                self.syn_input.value = ",".join(data.get("synonyms", []))
                self.exc_input.value = ",".join(data.get("exclude", []))
                self.cron_input.value = data.get("schedule_cron", "0 10,14,20 * * *")
            except Exception as e:
                self.app.notify(str(e))

    async def on_button_pressed(self, event):
        if event.button.id == "cancel":
            self.app.pop_screen()
            return
        if event.button.id == "save":
            payload = {
                "name": self.name_input.value,
                "query": self.query_input.value,
                "max_price": int(float(self.max_price_input.value or 0) * 100),
                "synonyms": [x.strip() for x in self.syn_input.value.split(",") if x.strip()],
                "exclude": [x.strip() for x in self.exc_input.value.split(",") if x.strip()],
                "schedule_cron": self.cron_input.value,
            }
            try:
                if self.edit_id:
                    await self.app.api.put(f"/search-configs/{self.edit_id}", json=payload)
                else:
                    payload["id"] = None
                    await self.app.api.post("/search-configs", json=payload)
                self.app.pop_screen()
            except Exception as e:
                self.app.notify(str(e))
