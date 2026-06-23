import inspect
import gradio as gr
from gradio.components.chatbot import Chatbot

print('gradio version:', gr.__version__)
print('Chatbot init signature:', inspect.signature(Chatbot.__init__))
print('Chatbot param names:', list(inspect.signature(Chatbot.__init__).parameters.keys()))
