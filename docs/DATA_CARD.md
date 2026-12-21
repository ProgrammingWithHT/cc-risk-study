# Data card: function-level complexity metrics of 16 JavaScript and PHP projects

## Summary

| | |
|---|---|
| Unit | one function or method (named, anonymous, arrow function, closure) |
| Size | 50,461 functions (22,567 JavaScript, 27,894 PHP) from 5,290 files, 854.7 kLOC |
| Projects | 8 JavaScript and 8 PHP open-source projects, each pinned to a release tag and commit |
| Target | risk level from cyclomatic complexity (CC): Low (CC <= 10), Medium (11-20), High (> 20) |
| Class balance | Low 46,762 (92.7%), Medium 2,535 (5.0%), High 1,164 (2.3%) |
| Files | `data/functions.csv`, `data/files.csv`, `data/projects.csv` |
| Regenerate | `python -m ccrisk.mine` (about 10 minutes, needs network access to GitHub) |

## Why this dataset exists

The original version of the study used metrics from a company's production code, which cannot
be shared. This dataset replaces it with metrics from public code so that every number in the
paper can be checked and reproduced. The private data can still contribute through the
synthetic twin described in [SYNTHETIC_TWIN.md](SYNTHETIC_TWIN.md).

## Projects

| Project | Repository | Release | Commit | Language | Domain | License | Files | kLOC | Functions |
|---|---|---|---|---|---|---|---:|---:|---:|
| express | expressjs/express | v5.3.0 | `cf6722bf89` | JavaScript | Web framework | MIT | 7 | 1.1 | 109 |
| lodash | lodash/lodash | 4.18.1 | `cb0b9b9212` | JavaScript | Utility library | MIT | 1 | 6.0 | 692 |
| moment | moment/moment | 2.31.0 | `15b45d48a1` | JavaScript | Date library | MIT | 109 | 5.5 | 368 |
| webpack | webpack/webpack | v5.113.0 | `e9f0c9b254` | JavaScript | Build tool | MIT | 817 | 227.5 | 13,389 |
| eslint | eslint/eslint | v10.16.0 | `e369c141c2` | JavaScript | Static analysis | MIT | 389 | 63.7 | 3,968 |
| knex | knex/knex | 3.3.0 | `e25d54bcb7` | JavaScript | SQL query builder | MIT | 145 | 17.9 | 1,898 |
| sequelize | sequelize/sequelize | v6.37.8 | `cb7f99ad05` | JavaScript | ORM | MIT | 80 | 21.3 | 1,570 |
| jquery | jquery/jquery | 4.1.0 | `d81ebb2fb8` | JavaScript | DOM library | MIT | 138 | 6.8 | 573 |
| laravel | laravel/framework | v13.45.0 | `d511e1f637` | PHP | Web framework | MIT | 1,754 | 129.4 | 12,355 |
| composer | composer/composer | 2.11.3 | `e4a580d4d4` | PHP | Dependency manager | MIT | 321 | 49.9 | 2,501 |
| guzzle | guzzle/guzzle | 8.6.2 | `d55f64afcb` | PHP | HTTP client | MIT | 76 | 12.9 | 672 |
| monolog | Seldaek/monolog | 3.13.0 | `1f5f55bb4a` | PHP | Logging library | MIT | 123 | 8.5 | 659 |
| phpmailer | PHPMailer/PHPMailer | v7.3.0 | `d99b27ac13` | PHP | E-mail library | LGPL-2.1 | 7 | 4.4 | 201 |
| wordpress | WordPress/WordPress | 7.1.5 | `7be93a9688` | PHP | CMS application | GPL-2.0-or-later | 804 | 247.7 | 8,120 |
| codeigniter | codeigniter4/CodeIgniter4 | v4.7.6 | `37bf5856b8` | PHP | Web framework | MIT | 447 | 49.0 | 3,164 |
| slim | slimphp/Slim | 4.16.0 | `74fd3afe69` | PHP | Micro-framework | MIT | 72 | 3.1 | 222 |

Full commit hashes are in `data/projects.csv`. Selection criteria: widely used, actively
maintained, permissively licensed or GPL-compatible projects that cover libraries, frameworks,
tools and one large application in each language, with production code in clearly separated
directories.

## How the data were produced

1. **Scope.** Only the production source directories listed under `include` in
   `config/projects.yaml`; only files in the project's language (`.js/.mjs/.cjs` or `.php`).
2. **Exclusions.** Directories named `test(s)`, `spec`, `fixtures`, `examples`, `docs`,
   `benchmark(s)`, `stubs`, `polyfills`, `dist`, `build`, `vendor`, `node_modules`,
   `third_party`/`ThirdParty`; minified or bundled files (by name, or lines longer than 1,000
   characters, or an average line longer than 150); and the third-party libraries that WordPress
   bundles (getID3, IXR, PHPMailer, Requests, SimplePie, Text_Diff, sodium_compat, the PHP AI
   client, AtomLib, avifinfo, Services_JSON, phpass, POP3, Snoopy, PclZip and the FTP classes).
3. **Function metrics.** Lizard 1.26.1 gives CC, NLOC, token count, parameter count and the
   start and end lines. Lizard attributes the decisions of a nested function to that function,
   so nested bodies are removed before the outer function's Halstead and MI values are computed.
4. **Halstead and MI.** A tokenizer for each language counts operators (keywords and
   punctuators) and operands (identifiers, variables, literals) after comments are removed. It
   recognises JavaScript regular-expression literals (so `/^\//` does not start a comment),
   tokenizes the expressions inside template literals, reads PHP heredoc and nowdoc strings as one
   string and skips inline HTML between `?>` and the next `<?php`. MI uses the formula of Radon (Microsoft variant with the comment term), rescaled to
   0-100: `MI = max(0, min(100, 100 * (171 - 5.2 ln V - 0.23 CC - 16.2 ln NLOC + 50 sin(sqrt(2.46 * rad(C%)))) / 171))`.
5. **Duplicates.** Functions whose comment-free, whitespace-normalised source is identical are
   kept once (2,375 removed), so copied code does not count twice. Functions that Lizard reports
   on the same line (for example two callbacks) share their text but are different functions, so
   they are all kept.
6. **Labels.** Risk from CC with the SEI thresholds above. As a check, `decision_tokens` counts
   the tokens Lizard treats as decisions, with the tokenizer above: `if`, `for`, `while`, `case`,
   `catch`, `&&`, `||` and the ternary `?`, plus `??` (and `&&=`, `||=`, `??=`) in JavaScript and
   `elseif`, `foreach` and `match` in PHP; keyword-named members such as `promise.catch()` are not
   counted. `decision_tokens + 1` equals Lizard's CC for 94.7% of the functions.
   `lizard_extra_tokens` counts what Lizard 1.26.1 adds although it is not a decision: the `?` of
   PHP nullable types (`?int`), keyword-named PHP methods (`->match()`, `::for()`) and JavaScript
   default parameter values. With them, the two counts agree for 99.1% of the functions; the
   rest are mostly one-line callbacks whose line also holds decisions of the enclosing function.
   The extra tokens move 65 functions into a higher risk band, so Lizard's CC is used as is.

## Fields

`data/functions.csv`

| Column | Meaning |
|---|---|
| `id` | `project:file:start-end`, unique |
| `project`, `language`, `file`, `function` | origin of the function (`(anonymous)` for unnamed functions) |
| `start_line`, `end_line` | position in the file |
| `nloc` | non-comment, non-blank lines (Lizard) |
| `ccn` | McCabe cyclomatic complexity (Lizard) |
| `token_count` | number of tokens (Lizard) |
| `parameter_count` | number of parameters (Lizard) |
| `length` | physical span in lines, `end_line - start_line + 1`, including comments, blank lines and nested functions |
| `halstead_n1`, `halstead_n2`, `halstead_N1`, `halstead_N2` | distinct and total operators and operands |
| `halstead_volume`, `halstead_difficulty`, `halstead_effort` | Halstead measures |
| `comment_lines` | comment lines inside the function |
| `mi` | Maintainability Index, 0-100 |
| `decision_tokens` | rule-based decision count (see above) |
| `lizard_extra_tokens` | tokens Lizard counts towards CC that are not decisions (see above) |
| `risk` | Low / Medium / High |
| `src_hash` | SHA-1 of the normalised source, used for deduplication |

`data/files.csv`: per file `nloc`, `n_functions`, `ccn_total` (sum of function CC),
`halstead_volume`, `comment_lines` and `mi` computed on the whole file.

`data/projects.csv`: repository, release, commit, language, domain, license, files analysed and
skipped as generated, functions before and after deduplication, kLOC.

## Known limitations

* Lizard parses JavaScript and PHP heuristically; unusual syntax can split or merge functions.
* The Halstead tokenizer is an approximation: a `/` after `}` is read as division, regular
  expressions inside template expressions are not recognised, and string interpolation in PHP is
  part of the string. Absolute Halstead and MI values therefore differ slightly from other tools.
  CC, NLOC, tokens and parameters come from Lizard unchanged.
* Function text is taken line by line, so a one-line callback also contains the rest of its line
  (for example the enclosing call); its Halstead values include that code.
* PHP template files mix HTML and code; top-level code outside functions is not a function and is
  only counted in the file-level table.
* Release tags were the latest available in December 2026; a different release gives slightly
  different numbers, which is why the commits are recorded.
* The corpus is open source. Proprietary code may differ in size distribution and style, which
  is what the synthetic-twin workflow is meant to make measurable without sharing it.

## License and redistribution

The metric tables are derived facts about the source code and are released under CC BY 4.0
(cite the repository). The analysed code itself is not redistributed: the function sources used
by the text model are written to `data/interim/` (ignored by git) and are regenerated from the
pinned commits, each under its own license (see the License column).
