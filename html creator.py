import webbrowser
from pathlib import Path
import plotly as pl
import jinja2 as ji
from main import FlightSummary, log

def create_html_rapport(log):
    summary = FlightSummary.get_data(log)
    env = ji.Environment(
        loader=ji.FileSystemLoader("templates"),
        autoescape=ji.select_autoescape(),
    )

    template = env.get_template("template.html")
    html_content = template.render(summary=summary)
    output = Path(r"C:\Users\Asus\PycharmProjects\KNR logs\output\output.html")
    output.write_text(html_content, encoding="utf-8")
    webbrowser.open(output.as_uri())


create_html_rapport(log)
