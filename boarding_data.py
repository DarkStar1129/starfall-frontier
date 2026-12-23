"""The module for boarding.py: game_data.py needs it before the rest can load."""
BOARDING_BAY = {
    'boarding_bay': dict(name='Boarding Bay', price=1100, power=10, cpu=14, boarding_speed=.6, brig=6,
                         desc='Boarding jobs go 60% faster; room for 6 more captives.'),
}


def install_boarding_data(modules):
    modules['utility'].update(BOARDING_BAY)
