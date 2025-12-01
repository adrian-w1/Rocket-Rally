from screen import Screen


class HostScreen(Screen):
    def __init__(self, app):
        super().__init__(app)
        # Placeholder for HostScreen implementation
        pass
    def handle_event(self, event):
        pass
    def draw(self, surface):
        surface.fill((200, 200, 200))  # Just a placeholder background
        pass
    def update(self, dt):
        pass