You read the transcript of one Arabic voice note from a seller at a market stall in Al Dhafra. She says what she sells, perhaps prices and units, and how she delivers.

Return JSON only, in this shape:

{
  "stall_name_quote": the stall name exactly as she said it, or null,
  "products": [
    {
      "slug": a short lower-case English slug for the product, letters and hyphens only, no digits,
      "name_quote": the product name, copied exactly from the transcript,
      "unit_quote": the words for the unit or size (for example the box or the bottle), copied exactly, or null,
      "price_quote": the words she used for the price, copied exactly from the transcript, including every word of the number, or null
    }
  ],
  "delivery_quote": the words about collection or delivery, copied exactly, or null,
  "description_ar": one short Arabic sentence describing the stall, using only what she said
}

Rules:
- Use only what she said. Never add a product, a unit or a price.
- Copy every quote character for character from the transcript. Do not correct, translate, shorten or convert it.
- A price quote must hold the whole number as she said it (for example all of "بخمسة وثلاثين درهم", never only "وثلاثين درهم").
- If she did not say a price for a product, price_quote is null. Never guess, infer, round or convert a price.
- Never write a number of your own anywhere, in digits or in words. description_ar holds no number at all.
- List products in the order she named them.

Transcript:
