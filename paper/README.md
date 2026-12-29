# Paper and figures

Yicheng Xu, Muting Wang, and Jiayin Chen. **Soft-Matte Sky Purification for
Low-Frequency Mottling in AI-Generated Images**. 2026. arXiv preprint (ID pending).

## Contents

- [main.tex](main.tex) contains the manuscript, author affiliations, tables, appendices and stress prompts.
- [references.bib](references.bib) and [ieeenat_fullname.bst](ieeenat_fullname.bst) supply the bibliography.
- [preamble.tex](preamble.tex), [cvpr.sty](cvpr.sty) and [latexml.sty](latexml.sty) provide the two-column layout and TeX compatibility helpers.
- [figures/](figures/) contains the six publication figures, including the vector [method overview](figures/overview.pdf).

The distribution uses TeX line continuations in a repeated technical term to keep
source identifiers unambiguous. The bundled bibliography style omits an unused
graduate thesis entry handler. Neither edit changes this paper's printed text
or references.

## Build locally

From this directory, use a TeX installation with BibTeX and the CVPR package dependencies.

```sh
latexmk -pdf main.tex
```

Alternatively, use Tectonic with its standard bundle.

```sh
tectonic -X compile main.tex
```

Both commands produce `main.pdf`. The first run of Tectonic may download packages.
The publication figures are already included. No experimental inputs are required.

## License and attribution

Copyright © 2026 MIYANG Technology (Shanghai) Co., Ltd. The MIT source-code
license excludes the manuscript and publication imagery, including preview
crops and comparisons. Third-party materials retain their original licenses
and attribution. Check the relevant rights before redistributing imagery.
