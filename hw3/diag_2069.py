from jinja2 import Environment, meta
from jinja2.idtracking import Symbols, FrameSymbolVisitor
from jinja2.compiler import CodeGenerator
import jinja2.idtracking as idt

env = Environment()
SRC = ("{% if c %}{% set o=1 %}{% elif d %}{% set o=2 %}{% else %}{% set o=3 %}{% endif %}{{ o }}")
def show(tag, s):
    print(f"  {tag}: level={s.level} refs={s.refs} loads={s.loads} stores={s.stores}")

# H1: trace branch_update inputs/outputs
orig = Symbols.branch_update
def traced(self, branches):
    print("branch_update called")
    show("self before", self)
    for i, b in enumerate(branches): show(f"branch[{i}]", b)
    orig(self, branches)
    show("self after ", self)
Symbols.branch_update = traced
print("== H1/H2: Symbols trace (root template scope)")
ast = env.parse(SRC)
print("== meta result:", meta.find_undeclared_variables(ast))
Symbols.branch_update = orig

# H3: which frame's enter_frame reports 'o'
from jinja2.meta import TrackingCodeGenerator
og = TrackingCodeGenerator.enter_frame
def ef(self, frame):
    og(self, frame)
    print("  enter_frame level", frame.symbols.level, "loads:", frame.symbols.loads)
TrackingCodeGenerator.enter_frame = ef
print("== H3: enter_frame per frame")
cg = meta.find_undeclared_variables(ast)
TrackingCodeGenerator.enter_frame = og

# H4: does the else-branch alone (no elif) and the empty-elif list matter?
print("== H4: elif_ empty -> inner_visit(()) yields an unmodified copy")
ast2 = env.parse("{% if c %}{% set o=1 %}{% else %}{% set o=2 %}{% endif %}{{ o }}")
if_node = ast2.body[0]
print("  elif_ =", if_node.elif_, "else_ non-empty:", bool(if_node.else_))

print("== H5: what does the compiler emit? (is the resolve load real code?)")
for src in ["{% if c %}{% set o=1 %}{% else %}{% set o=2 %}{% endif %}{{ o }}",
            "{% if c %}{% set o=1 %}{% endif %}{{ o }}"]:
    print(src); print(env.compile(src, raw=True))

print("== H6: does assigning before the if suppress it? (self.stores filter)")
print(" ", meta.find_undeclared_variables(env.parse("{% set o=0 %}{% if c %}{% set o=1 %}{% else %}{% set o=2 %}{% endif %}{{ o }}")))

print("== H7: is the result coming from the branch frames, or the overwrite loop?")
# patch: skip final overwrite by recomputing branch_update without it
def no_overwrite(self, bs):
    stores=set()
    for b in bs: stores.update(b.stores)
    stores.difference_update(self.stores)
    for s in bs:
        self.refs.update(s.refs); self.loads.update(s.loads); self.stores.update(s.stores)
Symbols.branch_update = no_overwrite
print("  without overwrite loop, full-else:", meta.find_undeclared_variables(env.parse("{% if c %}{% set o=1 %}{% else %}{% set o=2 %}{% endif %}{{ o }}")))
print("  without overwrite loop, no else  :", meta.find_undeclared_variables(env.parse("{% if c %}{% set o=1 %}{% endif %}{{ o }}")))
Symbols.branch_update = orig

print("== H8: per-branch stores for the issue template")
ast3 = env.parse("{% if c %}{% set o=1 %}{% elif d %}{% set o=2 %}{% else %}{% set o=3 %}{% endif %}")
n = ast3.body[0]
print("  body type", type(n.body[0]).__name__, "| elif_ items:", [type(x).__name__ for x in n.elif_], "| elif item .else_:", n.elif_[0].else_)
