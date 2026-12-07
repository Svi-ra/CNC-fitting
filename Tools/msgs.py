"""msgs.py -- the order check's messages in Russian, Romanian and English.

A message is built once in all three languages and travels as a plain
Russian str -- printing it, joining it, comparing it all work as before --
that carries its other languages in .tr:

    m = M("тело %s не замкнуто", "corpul %s nu e închis", "body %s is not closed", name)
    m            -> "тело … не замкнуто"
    m.tr["en"]   -> "body … is not closed"

An argument that is itself a message is put in each language as that
language's text, so phrases nest. Adding a plain str to a message gives a
plain str and loses the translations: glue messages with cat() and join().
check_order.py puts .tr on each finding as "msg_tr" for the browser page.

Standard library only.
"""

LANGS = ("ro", "en")


class Msg(str):
    """Russian text, with .tr = {"ro": ..., "en": ...}."""
    tr = {}


def _in(a, lang):
    if isinstance(a, Msg):
        return a.tr.get(lang, str(a))
    if isinstance(a, tuple):
        return tuple(_in(x, lang) for x in a)
    return a


def _fill(t, args, lang):
    return t % tuple(_in(a, lang) for a in args) if args else t


def M(ru, ro, en, *args):
    """A message from three templates and the arguments they share."""
    m = Msg(_fill(ru, args, None))
    m.tr = {"ro": _fill(ro, args, "ro"), "en": _fill(en, args, "en")}
    return m


def same(text):
    """Text that reads the same in every language: a name, a number."""
    m = Msg(text)
    m.tr = {k: str(text) for k in LANGS}
    return m


def tr_of(x, lang):
    """x in lang: a message's translation, anything else as it is."""
    return _in(x, lang) if isinstance(x, Msg) else str(x)


def cat(*parts):
    """Messages and plain text one after another."""
    m = Msg("".join(str(p) for p in parts))
    m.tr = {k: "".join(tr_of(p, k) for p in parts) for k in LANGS}
    return m


def join(sep, items):
    """sep.join(items) in every language; sep may itself be a message."""
    items = list(items)
    m = Msg(str(sep).join(str(i) for i in items))
    m.tr = {k: tr_of(sep, k).join(tr_of(i, k) for i in items) for k in LANGS}
    return m


def translations(x):
    """{"ro": ..., "en": ...} for a message, None for plain text."""
    return dict(x.tr) if isinstance(x, Msg) and x.tr else None
