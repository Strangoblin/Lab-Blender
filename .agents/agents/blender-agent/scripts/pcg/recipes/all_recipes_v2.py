"""Static compiler dispatch for versioned registry identities, no legacy builder."""
from pcg.recipes.terrace import compile_recipe as terrace
from pcg.recipes.semi_detached import compile_recipe as semi
from pcg.recipes.dogleg import compile_recipe as dogleg
from pcg.recipes.slab import compile_recipe as slab
from pcg.recipes.batch1_houses import compile_recipe as house
from pcg.recipes.batch1_towers import compile_recipe as tower
from pcg.recipes.batch2_remaining import compile_recipe as second
from pcg.core.rna import interface_sockets


def compile_registered(row, source, capture, plan):
    recipe_id = row['id']
    if recipe_id == 0:
        result = terrace(source, capture, plan)
    elif recipe_id == 2:
        result = semi(source, capture, plan)
    elif recipe_id == 7:
        result = dogleg(source, capture, plan)
    elif recipe_id == 9:
        result = slab(source, capture, plan)
    elif recipe_id in (1, 3, 4):
        result = house(source, capture, plan)
    elif recipe_id in (8, 10):
        result = tower('concrete' if recipe_id == 8 else 'curtain', source, capture, plan)
    elif recipe_id in (5, 6, 11):
        result = second(source, capture, plan)
    else:
        raise ValueError('No registered native compiler: ' + str(recipe_id))
    tree, metadata = result
    if tree.name != row['root_group']:
        raise ValueError('Compiler returned a different native root')
    # A source recipe selector is private after direct classification routing.
    # Keep the frozen pilot's compiler and saved UI bytes unchanged.
    hidden = []
    daily = set(row['input_map'].values())
    for socket in interface_sockets(tree).values():
        if socket.name not in daily and not socket.hide_in_modifier:
            socket.hide_in_modifier = True
            hidden.append(socket.name)
    metadata = {**metadata, 'package_private_inputs_hidden':hidden}
    return tree, metadata
