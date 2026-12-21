# Assignment for discussion

**Input.** “In `cards`, clarify whether a draft can be saved without an ISBN. Compare `CONTRACT_ID@1` and `SCENARIO_ID@1`. After I make a decision, update only those materials; leave the code alone.”

**Result.** “For the same card without an ISBN, the contract forbids saving it, while the example leaves the card in drafts. Validating on save would prevent the author from setting aside an incomplete card. I recommend validating the ISBN at publication: the draft stays available, and a card without an ISBN will not be published. Can you confirm that saving such a draft is allowed?”

If the owner confirms only that publication should be rejected, return that decision and leave the question of saving open. After an authorized change, return the exact versions, the agreed outcomes, and the limits of verification.
