from textual.screen import Screen
from textual.app import ComposeResult
from textual.widgets import Static, TextArea, Button, Footer
from textual.binding import Binding

class SettingsScreen(Screen):
    BINDINGS = [Binding("escape", "go_back", "Volver")]

    def compose(self) -> ComposeResult:
        yield Static("Template Email", classes="title")
        self.template_area = TextArea(id="tmpl")
        yield self.template_area
        yield Button("Guardar", id="save")
        yield Footer()

    def action_go_back(self):
        if len(self.app.screen_stack) > 1:
            self.app.pop_screen()

    async def on_mount(self):
        try:
            data = await self.app.api.get("/notification-template")
            self.template_area.text = data.get("template", "")
        except Exception as e:
            self.app.notify(str(e))

    async def on_button_pressed(self, event):
        if event.button.id == "save":
            try:
                await self.app.api.put("/notification-template", json={"template": self.template_area.text})
                self.app.notify("Guardado")
            except Exception as e:
                self.app.notify(str(e))
