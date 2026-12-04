# Equipment image assets

Eight transparent PNGs are bundled in `media/equipment/`: `transformer.png`, `bushings.png`, `oltc.png`, `breakers.png`, `ctvt.png`, `arresters.png`, `relays.png`, and `dc.png`.

The built-in image-generation tool was used for this project. These are representative catalogue-style illustrations; none is presented as a verified photograph of a named site asset. Transformer reference: `docs/approved-layout.png`, the equipment shown in the right-hand Selected equipment card. Generated originals were copied into the project before packaging. Existing media was retained.

## Prompt set

Common generation prompt for the seven additional categories:

> Use case: product-mockup. Asset type: representative equipment image for TECM substation operations dashboard. Photorealistic industrial catalogue photograph, three-quarter front view, complete equipment isolated on genuinely transparent background, square composition, ample margin so no part is clipped, realistic metal and porcelain textures, soft neutral studio light, crisp professionally detailed, no text, no labels, no logos, no watermarks. This is a representative illustration, not a site photograph. Subject:

The following subject was appended for each image:

- **Bushings:** one complete high-voltage transformer bushing, tall brown glazed porcelain sheds, silver terminal cap, grey mounting flange and visible lower insulating stem; isolated upright.
- **On-load tap changer:** an on-load tap changer assembly for a power transformer, cylindrical oil compartment and selector mechanism with a separate compact grey motor-drive cabinet beside it; mechanically plausible industrial assembly.
- **Circuit breaker:** one outdoor three-pole high-voltage SF6 live-tank circuit breaker on a galvanised steel support frame, three ribbed grey porcelain interrupting columns and a grey operating mechanism cabinet, complete base visible. The resulting representative image has a common lower enclosure; it is labelled generically as a circuit breaker, not a verified live-tank model.
- **CT/VT:** one outdoor high-voltage oil-filled current transformer, tall brown porcelain insulator column, silver current transformer head with two primary terminals, grey grounded base and secondary terminal box. Complete instrument transformer. This category uses a CT representative image; a VT model may differ.
- **Surge arrester:** one outdoor high-voltage metal-oxide surge arrester, tall grey polymer shed column, silver top terminal and corona ring, insulated grounded mounting base with small discharge counter beside the base.
- **Protection relay:** one modern substation protection relay IED, compact dark charcoal 19-inch-style front panel housing, realistic small LCD display, navigation keys, trip/status LEDs and front service port. No readable text or invented branding. Show front and side of full housing.
- **DC system:** one substation station-battery and DC charger installation, open grey industrial battery cabinet revealing neatly aligned battery cells on two shelves and a separate matching grey DC charger cabinet with meters, complete system viewed at three-quarter angle.

Transformer extraction prompt:

> Use case: background-extraction. Input image is the approved TECM dashboard. Extract ONLY the transformer pictured inside the right-hand Selected equipment card. Reproduce that same grey oil-immersed power transformer, same three brown high-voltage bushings, conservator tank, cooling radiator fins and grey plinth, three-quarter front view, at higher resolution. Remove ALL dashboard interface, words, numbers, card background and buttons. Complete isolated transformer on genuinely transparent background. Preserve the appearance and proportions of the pictured transformer. Square image, large centred equipment with 8% margin, no cropping.

The operating animations are code-rendered explanatory mechanisms and signal paths laid out beside the equipment renders. They are not videos of actual site equipment and are not linked to live operational states.
