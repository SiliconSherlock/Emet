# Contributing

Thank you for helping. Please read this first: the project has an unusual rule.

## The rule

**Verse citations against verse citations.** Nothing else goes in.

- No commentary, explanation or articles on the TaNaKh side.
- No links to other websites, and nobody quoted as an authority.
- Claims are worded as they are usually made, fairly and in one sentence.
- Only arguments based on scripture.

## Report a mistake

Open an issue: "Wrong verse or reference", "New claim" or "Website problem".
Give the claim number and the verses. For a security problem, do not open an
issue; see [SECURITY.md](SECURITY.md).

## Propose a change

1. Fork the repository and make a branch.
2. Make the change: [editing the content](guide/content.md) or
   [development](guide/development.md).
3. Rebuild and run the tests.
4. Open a pull request and fill in the checklist.

To verify passages, the review page is the easiest way: see
[reviewing the content](guide/reviewing.md).

Small pull requests are easier to review: a few claims at a time. Leave
`verified` as `false` unless you give the source you checked it against.

Please leave `book/Emet.pdf` out of a pull request; a maintainer rebuilds it
when publishing, because it is large.

By contributing, you confirm the work is yours to give and quotes no copyrighted
text. Be respectful: see the [code of conduct](CODE_OF_CONDUCT.md).
