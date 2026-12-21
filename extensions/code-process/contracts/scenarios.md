# Assignment for scenario analysis

**Input.** “For the author of a new card, check the boundary between saving and publishing against `CONTRACT_ID@2`. The card is complete except for the ISBN. Provide an example and a meaningful rejection case without running the product.”

**Result.** “Under `CONTRACT_ID@2`, the author saves the card and sees it in drafts. They submit the same card for publication, and the request is rejected because the ISBN is missing. The card does not appear among published cards, and the draft is still available. After adding an ISBN, the author can try again. This illustrates the contract; the product was not run.”
