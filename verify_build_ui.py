from app.ui.gradio_app import build_ui

demo = build_ui()
print(type(demo).__name__)
print('BUILD_OK')
