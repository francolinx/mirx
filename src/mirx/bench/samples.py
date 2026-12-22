"""Pages built the ways real sites build theirs, for src/mirx/bench/eyes.py: no site's own code or words, only the patterns
(a table made of plain boxes, a price in four pieces, text only a screen reader gets, a field that is greyed out, ...)."""

from __future__ import annotations

CSS = """body{font:14px/1.4 Arial,sans-serif;margin:16px;color:#222}*{box-sizing:border-box}.row{display:flex;gap:12px;padding:4px 0;border-bottom:1px solid #eee}
.row>*{flex:1}.sr{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0,0,0,0);white-space:nowrap}.off{position:absolute;left:-10000px;top:auto;width:1px;height:1px;overflow:hidden}
.card{border:1px solid #ddd;padding:10px;width:220px}.wrap{display:flex;flex-wrap:wrap;gap:12px}table{border-collapse:collapse}td,th{border:1px solid #ddd;padding:4px 8px;text-align:left}
.badge{display:inline-block;border-radius:9px;background:#dfd;padding:1px 8px}label{display:block;margin:8px 0 2px}input,select,textarea{padding:4px}button{padding:4px 10px}
.cut{width:140px;overflow:hidden;white-space:nowrap;text-overflow:ellipsis}"""


def page(title: str, body: str, css: str = "", script: str = "") -> str:
    return (f"<!doctype html><html lang=en><head><meta charset=utf-8><title>{title}</title><style>{CSS}{css}</style></head><body>{body}"
            + (f"<script>{script}</script>" if script else "") + "</body></html>")


def rows(cells: list[list[str]], tag: str = "div", cell: str = "div", role: str = "", cell_role: str = "") -> str:
    r, c = f' role="{role}"' if role else "", f' role="{cell_role}"' if cell_role else ""
    return "".join(f'<{tag} class=row{r}>' + "".join(f"<{cell}{c}>{x}</{cell}>" for x in row) + f"</{tag}>" for row in cells)


ORDERS = [[f"#10{40 + i}", ["Dana Webb", "Omar Haddad", "Lena Ortiz"][i % 3], "Paid" if i % 4 else "Refunded", "Unfulfilled" if i % 3 else "Fulfilled",
           f"${20 + 15 * (i % 2)}.00", "Standard", "2 items" if i % 2 else "1 item", "Dec 21"] for i in range(16)]

PAGES: dict[str, str] = {
    "summary": page("Checkout", "<h1>Order summary</h1>" + "".join(
        f'<div class=row style="width:300px"><span>{a}</span><span>{b}</span></div>' for a, b in
        [("Items", "$24.00"), ("Shipping", "$0.00"), ("Tax", "$0.00"), ("Discount", "$0.00"), ("Total", "$24.00")]) + "<button>Place your order</button>"),
    "details": page("Order", "<h1>Order #1042</h1><dl>" + "".join(f"<dt>{a}</dt><dd>{b}</dd>" for a, b in [
        ("Payment", "Paid"), ("Deposit", "Paid"), ("Ship by", "Dec 23, 2026"), ("Deliver by", "Dec 23, 2026"), ("Billing", "12 Mill St, Dayton OH"),
        ("Shipping", "12 Mill St, Dayton OH"), ("Phone", "Not given"), ("Email", "Not given")]) + "</dl>"),
    "boxes-table": page("Orders", "<h1>Orders</h1>" + rows([["Order", "Customer", "Payment", "Fulfillment", "Total", "Delivery", "Items", "Date"], *ORDERS])),
    "aria-grid": page("Orders", "<h1>Orders</h1><div role=grid aria-label=Orders>" + rows([["Order", "Customer", "Payment", "Fulfillment", "Total", "Delivery", "Items", "Date"]], role="row", cell_role="columnheader")
                      + rows([[f'<a href="#{r[0]}">{r[0]}</a>', *r[1:]] for r in ORDERS], role="row", cell_role="gridcell") + "</div>"),
    "table": page("Bills", "<h1>Bills</h1><table><thead><tr><th><input type=checkbox aria-label='Select all'></th><th>Reference</th><th>Vendor</th><th>Terms</th><th>Tax</th><th>Total</th><th></th></tr></thead><tbody>"
                  + "".join(f"<tr><td><input type=checkbox aria-label='Select {r}'></td><td><a href=#>{r}</a></td><td>{v}</td><td>{t}</td><td>{x}</td><td>{m}</td><td><button>Pay</button> <button aria-label='More for {r}'>⋯</button></td></tr>"
                            for r, v, t, x, m in [("MA-5065", "Marlow Software", "Net 30", "7%", "$96.15"), ("ST-2316", "Stitch and Sole", "Net 30", "None", "$96.15"),
                                                  ("BU-7771", "Buckeye Couriers", "Net 7", "None", "$96.15"), ("HA-3493", "Harbor Electric", "—", "7%", "$1,348.99")])
                  + "<tr><td colspan=5>Total</td><td>$1,637.44</td><td></td></tr></tbody></table>"),
    "cards": page("Shop", "<h1>Results</h1><div class=wrap>" + "".join(
        f"<div class=card><a href=#{i}>{n}</a><div><span class=price><span class=off>${a}.{c}</span><span aria-hidden=true><span>$</span><span>{a}</span><sup>{c}</sup></span></span> <s>${a + 5}.{c}</s></div>"
        f"<div>4.{i} out of 5 stars <a href=#r{i}>({i * 37})</a></div><div>Get it by Wed, Dec 23</div><button>Add to cart</button></div>"
        for i, (n, a, c) in enumerate([("AA batteries, 48 pack", 15, 99), ("AA batteries, 24 pack", 11, 49), ("AAA batteries, 48 pack", 15, 99), ("9V batteries, 8 pack", 13, 99)], 1)) + "</div>"),
    "price-for-readers": page("Offer", "<h1>Canvas tote</h1><p><span class=sr>Sale price $34.00</span><span aria-hidden=true>$34.00</span> <span class=sr>Regular price $48.00</span><s aria-hidden=true>$48.00</s></p>"
                              "<p>Status <span class=badge><span class=sr>Complete</span><span aria-hidden=true>●</span> Paid</span> <span class=badge>Unfulfilled</span></p>"),
    "form": page("New vendor", "<h1>New vendor</h1><form><label for=a>Company name <span>*</span></label><input id=a value='Marlow Software'>"
                 "<label>Contact <input value='Priya Nair'></label><input placeholder='Phone number'><label for=t>Payment terms</label><select id=t><option>Net 15<option selected>Net 30<option>Net 45</select>"
                 "<fieldset><legend>Ship by</legend><label><input type=radio name=s checked> Ground</label><label><input type=radio name=s> Air</label></fieldset>"
                 "<div><input type=checkbox id=c checked><span>We can send samples</span></div><label for=e>Email</label><input id=e value='priya@' aria-invalid=true><div role=alert style='color:red'>Enter a whole address</div>"
                 "<label for=n>Notes</label><textarea id=n rows=3 cols=40>Call before noon.\nLeave at dock 4.</textarea><div><button type=submit>Save</button> <button type=button>Cancel</button></div></form>"),
    "greyed-out": page("Bill", "<h1>Bill MA-5065</h1><label for=v>Vendor</label><input id=v disabled value='Marlow Software'><label for=t>Total</label><input id=t readonly value='$96.15'>"
                       "<label for=s>Status</label><select id=s disabled><option selected>Waiting for approval</select><label><input type=checkbox disabled checked> Tax included</label>"
                       "<p><button disabled>Approve</button> <button>Comment</button></p><p>You cannot approve your own bill.</p>"),
    "chat": page("Team chat", "<h1>#shipping</h1>" + "".join(
        f"<div class=msg style='padding:6px 0'><b>{who}</b> <span style='color:#777'>{at}</span><div>{text}</div><button aria-label='{n} reactions'>👍 {n}</button> <a href=#>{r} replies</a></div>"
        for who, at, text, n, r in [("Mateo Ruiz", "10:42 AM", "Pallets are booked.", 2, 2), ("Mateo Ruiz", "10:42 AM", "Thursday, 2 PM.", 2, 3), ("Keiko Mori", "10:43 AM", "Thursday, 2 PM.", 1, 2)])
        + "<div role=textbox contenteditable=true aria-label='Message #shipping' style='border:1px solid #999;padding:6px'>On my way</div><button>Send</button>"),
    "mail-rows": page("Inbox", "<h1>Inbox</h1><div role=main>" + "".join(
        f"<div role=row tabindex=0 class=row><div role=checkbox aria-checked=false aria-label='Select'></div><div>{'<b>' + w + '</b>' if u else w}</div><div><span>{s}</span> <span style='color:#777'>- {t}</span></div><div>{d}</div></div>"
        for w, s, t, d, u in [("Omar Haddad", "Wholesale", "What would 40 pairs cost us?", "Dec 16", 1), ("Samir Patel", "Wholesale", "Do you offer wholesale pricing?", "Dec 14", 0),
                              ("Lena Ortiz", "Wholesale", "Do you offer wholesale pricing?", "Dec 14", 0)]) + "</div>"),
    "shadow": page("Settings", "<h1>Settings</h1><x-panel></x-panel>", script="""customElements.define('x-panel', class extends HTMLElement{connectedCallback(){
        const s=this.attachShadow({mode:'open'});s.innerHTML='<p>Plan: Basic</p><p>Seats: 5 of 5 used</p><label>Store name <input value="Harbor Goods"></label><button>Save changes</button><slot></slot>'}})"""),
    "frame": page("Editor", "<h1>Page editor</h1><iframe title=Preview width=600 height=220 srcdoc=\"<h2>Holiday hours</h2><p>Open until 8 PM</p><p>Closed Dec 25</p><button>Edit block</button><input value='Holiday hours'>\"></iframe><p>Last saved 10:42 AM</p>"),
    "tabs": page("Vendor", "<h1>Marlow Software</h1><div role=tablist><button role=tab aria-selected=true>Bills</button><button role=tab aria-selected=false>Contacts</button><button role=tab aria-selected=false>Files</button></div>"
                 "<div role=tabpanel><p>3 open bills</p><p>3 paid bills</p></div><button aria-expanded=false>Bank details</button><button aria-expanded=true>Address</button><p>12 Mill St</p>"),
    "board": page("Board", "<h1>Holiday push</h1><div class=wrap>" + "".join(
        f"<section class=card><h2>{c}</h2><div>{len(t)}</div>" + "".join(f"<article><div>{x}</div><div>High</div><div>Dec 23</div><div>Priya</div></article>" for x in t) + "</section>"
        for c, t in [("To do", ["Pack orders", "Print labels"]), ("Doing", ["Count stock", "Call the carrier"]), ("Done", ["Book pallets"])]) + "</div>"),
    "month": page("Calendar", "<h1>December 2026</h1><div style='display:grid;grid-template-columns:repeat(7,1fr);gap:4px'>" + "".join(
        f"<div style='border:1px solid #ddd;min-height:62px;padding:3px'><div>{d}</div>" + ("<div>2 PM Pallets</div>" if d in (10, 17, 24) else "") + ("<div>Payroll</div>" if d in (11, 24) else "") + "</div>" for d in range(1, 32)) + "</div>"),
    "custom-select": page("Bill", "<h1>Enter bill</h1><div><span id=l1>Vendor</span><div role=combobox aria-labelledby=l1 aria-expanded=false tabindex=0 style='border:1px solid #999;padding:4px;width:220px'>Marlow Software</div></div>"
                          "<div><span>Account</span><div style='border:1px solid #999;padding:4px;width:220px;display:flex'><div>6520 Software</div><input aria-label=Account style='width:2px;border:0;padding:0'></div></div>"
                          "<div><span>Tax</span><button aria-haspopup=listbox>7%</button></div><div><span>Second tax</span><button aria-haspopup=listbox>7%</button></div>"),
    "meters": page("Stock", "<h1>Stock</h1><p>Canvas tote</p><progress value=30 max=100>30%</progress><p>30% left</p><p>Waxed tote</p><div role=progressbar aria-valuenow=30 aria-valuemin=0 aria-valuemax=100 aria-label='Waxed tote stock' style='background:#ddd;width:200px;height:12px'></div><p>30% left</p>"
                   "<label for=q>Budget</label><input id=q type=range min=0 max=100 value=40><output>$40</output>"),
    "chart": page("Sales", "<h1>Sales</h1><svg width=460 height=200 role=img aria-label='Sales by day'><g font-size=12>" + "".join(
        f"<rect x={20 + i * 85} y={150 - v} width=50 height={v} fill=steelblue></rect><text x={24 + i * 85} y={144 - v}>${v}</text><text x={24 + i * 85} y=170>{d}</text>" for i, (d, v) in enumerate([("Mon", 40), ("Tue", 90), ("Wed", 40), ("Thu", 120), ("Fri", 90)])) + "</g></svg><p>Total $380</p>"),
    "numbers": page("Product", "<h1>Canvas tote</h1><label for=q>Quantity</label><input id=q type=number value=12><label for=w>Weight</label><input id=w type=number value=12 step=0.1> lb"
                    "<label for=d>Ship by</label><input id=d type=date value=2026-12-23><label for=t>At</label><input id=t type=time value=14:30><label for=m>Mail</label><input id=m type=email value='dana@webb.example'><button>Save</button>",
                    ),
    "no-names": page("Lines", "<h1>Lines</h1>" + "".join(f"<div class=row><div>{n}</div><div>{p}</div><div style='flex:0 0 90px'><button class='btn icon-pencil'><svg width=14 height=14><rect width=14 height=14></rect></svg></button> "
                     f"<button id=remove-line-{i}><i class='fa fa-trash' style='display:inline-block;width:14px;height:14px;background:#999'></i></button></div></div>" for i, (n, p) in enumerate([("Tote", "$34.00"), ("Belt", "$34.00")]))
                     + "<div><input type=checkbox> <span>Gift wrap</span></div><div><input type=radio name=z> Ground <input type=radio name=z checked> Air</div><div>Coupon</div><input value=HOLIDAY><a href=#x><img width=20 height=20 src='data:image/gif;base64,R0lGODlhAQABAAAAACw='></a>"),
    "two-line-cells": page("Customers", "<h1>Customers</h1><table><tr><th>Customer</th><th>Status</th><th>Balance</th><th>Last order</th></tr>" + "".join(
        f"<tr><td><a href=#{i}>{n}</a><div style='color:#777'>{m}</div></td><td><span class=badge>{s}</span><div>since Dec 1</div></td><td>{b}<div>USD</div></td><td>Dec 20<br>10:42 AM</td></tr>"
        for i, (n, m, s, b) in enumerate([("Dana Webb", "dana@webb.example", "Active", "-$40.00"), ("Omar Haddad", "omar@haddad.example", "Active", "$0.00"), ("Lena Ortiz", "lena@ortiz.example", "On hold", "-$40.00")]))
        + "</table><div class=row style='width:300px'><button aria-label='Previous page' disabled>‹</button><span>1–20 of 57</span><button aria-label='Next page'>›</button></div>"),
    "option-cards": page("Delivery", "<h1>Delivery</h1><div role=radiogroup>" + "".join(
        f"<button role=radio aria-checked={c} style='display:block;width:300px;text-align:left;margin:6px 0'><div>{n}</div><div>{d}</div><div>{p}</div></button>" for n, d, p, c in [
            ("Standard", "Arrives Wed, Dec 23", "Free", "true"), ("Express", "Arrives Tue, Dec 22", "$14.00", "false"), ("Pickup", "Arrives Tue, Dec 22", "Free", "false")]) + "</div>"
        "<label class=card style='display:block'><input type=radio name=g checked> <b>Gift box</b><div>With a card</div><div>$4.00</div></label>"),
    "draft": page("Compose", "<h1>New message</h1><label for=to>To</label><input id=to value='omar@haddad.example'><label for=su>Subject</label><input id=su value='Re: Wholesale'><label for=b>Message</label>"
                  "<textarea id=b rows=9 cols=70>Hi Omar,\n\nThank you for reaching out about wholesale. We would be glad to work with you. You will get our price list by Friday, December 25, together with the terms for orders of 40 pairs and more.\n\nBest regards,\nHarbor Goods</textarea>"
                  "<div contenteditable=true role=textbox aria-label=Signature style='border:1px solid #999;padding:6px;width:300px'><p>Harbor Goods</p><p>12 Mill St, Dayton OH</p></div><button>Send</button>"),
    "folded": page("Help", "<h1>Help</h1><details><summary>Returns</summary><p>30 days.</p></details><details open><summary>Shipping</summary><p>2 to 4 days.</p></details><nav aria-label=Breadcrumb><a href=#1>Home</a> / <a href=#2>Help</a> / <span>Shipping</span></nav>"
                   "<ul role=listbox aria-label=Size><li role=option aria-selected=true>10</li><li role=option>10.5</li><li role=option aria-disabled=true>11</li></ul><p><kbd>Ctrl</kbd>+<kbd>K</kbd> to search</p>"),
    "toast": page("Product", "<h1>Canvas tote</h1><label for=p>Price</label><input id=p value='34.00'><button>Save</button><div role=status style='position:fixed;right:20px;bottom:20px;background:#222;color:#fff;padding:10px'>Product saved</div>"),
    "long-text": page("Files", "<h1>Files</h1>" + "".join(f"<div class=row><div class=cut title='{n}'>{n}</div><div>{k}</div><div>{s}</div></div>" for n, k, s in [
        ("Harbor Goods holiday price list 2026 final.pdf", "PDF", "1.2 MB"), ("Harbor Goods holiday price list 2026 final (2).pdf", "PDF", "1.2 MB"), ("scan_148.pdf", "PDF", "3.1 MB")])
        + "<p>" + "The warehouse door code changes on the first of every month and is sent to the shift lead only. " * 4 + "</p>"),
    "nested-links": page("News", "<h1>Updates</h1><ul>" + "".join(f"<li><a href=#{i}><h3>{t}</h3><p>{x}</p><time>Dec {20 - i}, 2026</time></a><button aria-label='Save {t}'>☆</button></li>" for i, (t, x) in enumerate([
        ("Freight rates go up", "By 4% from January."), ("New dock hours", "7 AM to 3 PM from January."), ("Holiday closing", "Closed December 25.")])) + "</ul>"),
    "icons": page("Editor", "<h1>Document</h1><div role=toolbar><button title=Bold><b>B</b></button><button aria-label=Italic aria-pressed=true><i>I</i></button><button><svg width=16 height=16><title>Insert image</title><rect width=16 height=16></rect></svg></button>"
                  "<button><img alt='Add link' width=16 height=16 src='data:image/gif;base64,R0lGODlhAQABAAAAACw='></button><button><i class=icon-trash></i></button></div><p>3 people are editing</p>"),
    "switches": page("Notifications", "<h1>Notifications</h1>" + "".join(f"<div class=row><span id=s{i}>{n}</span><button role=switch aria-checked={v} aria-labelledby=s{i} style='flex:0 0 60px'>{'On' if v == 'true' else 'Off'}</button></div>" for i, (n, v) in enumerate([
        ("New orders", "true"), ("Low stock", "true"), ("Refunds", "false"), ("Newsletters", "false")]))),
    "breaks": page("Address", "<h1>Ship to</h1><address>Dana Webb<br>12 Mill St<br>Dayton OH 45402<br>United States</address><h2>Bill to</h2><address>Dana Webb<br>12 Mill St<br>Dayton OH 45402<br>United States</address>"
                   "<p>Weight: <b>2</b> lb, <b>2</b> oz. Boxes: <b>2</b>.</p><pre>SKU    QTY\nTOTE     2\nBELT     2</pre>"),
    "dialog": page("Order", "<h1>Order #1042</h1><p>Total $96.15</p><button>Refund</button><div role=dialog aria-modal=true aria-label='Refund order' style='position:fixed;left:200px;top:120px;width:380px;background:#fff;border:2px solid #333;padding:14px'>"
                   "<h2>Refund order</h2><div class=row><span>Items</span><span>$96.15</span></div><div class=row><span>Refund</span><span>$96.15</span></div><label for=r>Reason</label><input id=r><button>Refund $96.15</button><button aria-label=Close>×</button></div>"),
}
