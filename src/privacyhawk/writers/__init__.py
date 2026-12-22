"""Built-in report writers, each a plug-in with the shape of model.Writer. Add your own (PDF, Excel, a ticket
in your tracker) with registry.add_writer() or a "privacyhawk.plugins" entry point."""
from .data_writers import CsvMapWriter, FixScriptWriter, JsonWriter, RetentionWriter, to_dict
from .html_writer import HtmlWriter, render_html

BUILTIN_WRITERS = [FixScriptWriter(), JsonWriter(), CsvMapWriter(), RetentionWriter(), HtmlWriter()]

__all__ = ["BUILTIN_WRITERS", "to_dict", "render_html"]
