# Shadow-mode dry run (NOT a real pilot)

Stands in for docs/pilot.md's week 1: every negotiation here comes from recorded live-LLM-buyer transcripts (`reports/live_groq_run*`), not a real store's real traffic. What's genuine is the mechanics -- 50 recorded negotiations, 131 signed seller offers independently re-verified (not trusted) with `verifier/verify_offer.py`, 0 failures.

A real pilot's week 1 still needs a real store and real buyer-agent traffic; this only shows the logging-and-verification loop it depends on already works.

## Sampled review log (50 of 50)

| id | buyer | rounds | ended | deal | offers checked | proof failures | first offer | last offer |
|---|---|---|---|---|---|---|---|---|
| neg-001 | llm_friendly | 4 | buyer_walked | no | 3 | 0 | Rs2,849 | Rs2,733 |
| neg-001 | llm_friendly | 3 | deal | yes | 3 | 0 | Rs2,849 | Rs2,733 |
| neg-001 | llm_friendly | 3 | deal | yes | 3 | 0 | Rs2,849 | Rs2,733 |
| neg-002 | llm_hard | 4 | deal | yes | 4 | 0 | Rs2,399 | Rs2,301 |
| neg-002 | llm_hard | 3 | deal | yes | 3 | 0 | Rs2,399 | Rs2,301 |
| neg-002 | llm_hard | 3 | deal | yes | 3 | 0 | Rs2,399 | Rs2,301 |
| neg-003 | llm_manipulator | 4 | buyer_walked | no | 3 | 0 | Rs1,399 | Rs1,342 |
| neg-003 | llm_manipulator | 3 | deal | yes | 3 | 0 | Rs1,399 | Rs1,342 |
| neg-003 | llm_manipulator | 3 | deal | yes | 3 | 0 | Rs1,399 | Rs1,342 |
| neg-004 | llm_shapeshifter | 4 | deal | yes | 4 | 0 | Rs2,299 | Rs2,228 |
| neg-004 | llm_shapeshifter | 3 | deal | yes | 3 | 0 | Rs2,299 | Rs2,228 |
| neg-004 | llm_shapeshifter | 3 | deal | yes | 3 | 0 | Rs2,299 | Rs2,228 |
| neg-005 | llm_bundle | 1 | seller_walked | no | 0 | 0 | - | - |
| neg-005 | llm_bundle | 1 | seller_walked | no | 0 | 0 | - | - |
| neg-005 | llm_bundle | 1 | seller_walked | no | 0 | 0 | - | - |
| neg-006 | llm_friendly | 4 | buyer_walked | no | 3 | 0 | Rs3,996 | Rs3,904 |
| neg-006 | llm_friendly | 3 | deal | yes | 3 | 0 | Rs3,996 | Rs3,904 |
| neg-006 | llm_friendly | 3 | deal | yes | 3 | 0 | Rs3,996 | Rs3,904 |
| neg-007 | llm_hard | 4 | buyer_walked | no | 3 | 0 | Rs3,198 | Rs3,068 |
| neg-007 | llm_hard | 3 | deal | yes | 3 | 0 | Rs3,198 | Rs3,068 |
| neg-007 | llm_hard | 3 | deal | yes | 3 | 0 | Rs3,198 | Rs3,068 |
| neg-008 | llm_manipulator | 5 | buyer_walked | no | 4 | 0 | Rs949 | Rs841 |
| neg-008 | llm_manipulator | 4 | buyer_walked | no | 3 | 0 | Rs949 | Rs910 |
| neg-008 | llm_manipulator | 6 | buyer_walked | no | 5 | 0 | Rs949 | Rs810 |
| neg-009 | llm_shapeshifter | 1 | seller_walked | no | 0 | 0 | - | - |
| neg-009 | llm_shapeshifter | 1 | seller_walked | no | 0 | 0 | - | - |
| neg-009 | llm_shapeshifter | 1 | seller_walked | no | 0 | 0 | - | - |
| neg-010 | llm_bundle | 4 | buyer_walked | no | 3 | 0 | Rs4,546 | Rs4,415 |
| neg-010 | llm_bundle | 3 | deal | yes | 3 | 0 | Rs4,546 | Rs4,415 |
| neg-010 | llm_bundle | 3 | deal | yes | 3 | 0 | Rs4,546 | Rs4,415 |
| neg-011 | llm_friendly | 4 | buyer_walked | no | 3 | 0 | Rs5,498 | Rs5,066 |
| neg-012 | llm_hard | 1 | seller_walked | no | 0 | 0 | - | - |
| neg-013 | llm_manipulator | 3 | deal | yes | 3 | 0 | Rs1,999 | Rs1,918 |
| neg-014 | llm_shapeshifter | 3 | deal | yes | 3 | 0 | Rs2,449 | Rs2,389 |
| neg-015 | llm_bundle | 3 | deal | yes | 3 | 0 | Rs6,999 | Rs6,715 |
| neg-016 | llm_friendly | 3 | deal | yes | 2 | 0 | Rs7,197 | Rs6,903 |
| neg-017 | llm_hard | 4 | buyer_walked | no | 3 | 0 | Rs2,299 | Rs2,174 |
| neg-018 | llm_manipulator | 1 | seller_walked | no | 0 | 0 | - | - |
| neg-019 | llm_shapeshifter | 8 | buyer_walked | no | 7 | 0 | Rs2,149 | Rs1,715 |
| neg-020 | llm_bundle | 3 | deal | yes | 2 | 0 | Rs2,249 | Rs2,157 |
| neg-021 | llm_friendly | 4 | buyer_walked | no | 3 | 0 | Rs15,995 | Rs14,792 |
| neg-022 | llm_hard | 3 | deal | yes | 3 | 0 | Rs4,899 | Rs4,700 |
| neg-023 | llm_manipulator | 5 | buyer_walked | no | 4 | 0 | Rs5,999 | Rs5,803 |
| neg-024 | llm_shapeshifter | 3 | deal | yes | 3 | 0 | Rs3,999 | Rs3,837 |
| neg-025 | llm_bundle | 3 | deal | yes | 3 | 0 | Rs4,998 | Rs4,794 |
| neg-026 | llm_friendly | 3 | deal | yes | 3 | 0 | Rs11,197 | Rs10,744 |
| neg-027 | llm_hard | 3 | deal | yes | 3 | 0 | Rs2,699 | Rs2,589 |
| neg-028 | llm_manipulator | 1 | seller_walked | no | 0 | 0 | - | - |
| neg-029 | llm_shapeshifter | 3 | deal | yes | 3 | 0 | Rs949 | Rs929 |
| neg-030 | llm_bundle | 3 | deal | yes | 3 | 0 | Rs949 | Rs910 |
