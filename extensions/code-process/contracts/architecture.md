# Assignment for architecture analysis

**Input.** “Use the save-and-publish scenario to determine who should be responsible for ISBN validation. Make a recommendation; do not change code. Compare the button path with a direct call to publish.”

**Result.** “I recommend validating the ISBN at the publication boundary: one check covers the button and the direct call, while the general save operation remains available for drafts. To verify this, save a card without an ISBN, try to publish it through each path, and confirm in both cases that publication is rejected and the card remains a draft. This is a proposal; responsibility for the current check has not been established.”
