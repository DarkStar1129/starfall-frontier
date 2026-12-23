"""The goods of smuggling.py and the module that hides them."""
GOODS = {
    'combat_stims': {'name': 'Combat stims', 'maker': 'helix', 'price': 34},
    'military_codes': {'name': 'Military codes', 'maker': 'union', 'price': 42},
    'raw_isotopes': {'name': 'Raw isotopes', 'maker': 'belt', 'price': 26},
}
HIDDEN_HOLD = {
    'smuggler_hold': dict(name="Smuggler's Hold", price=900, power=4, cpu=12, hidden_cargo=10,
                          desc='Hides 10 units of contraband from patrol scans.'),
}


def install_smuggling_data(modules):
    modules['utility'].update(HIDDEN_HOLD)
