# Contributors

## Paper authors

The [manuscript](paper/main.tex) lists the following authors and affiliations
for *Soft-Matte Sky Purification for Low-Frequency Mottling in AI-Generated Images*.

| Author | GitHub | Affiliations |
| --- | --- | --- |
| Muting Wang | [@MUWINGWANG](https://github.com/MUWINGWANG) | 1, 6 |
| Jiayin Chen | [@cnJane](https://github.com/cnJane) | 2, 1, 3, 4 |
| Shuangyi Zhang | [@zhangssyy](https://github.com/zhangssyy) | 1, 5 |
| Yicheng Xu | [@itshen](https://github.com/itshen) | 1, 5 |

1. Miyang Technology (Shanghai) Co., Ltd., Shanghai, China
2. Key Laboratory of System Software (Chinese Academy of Sciences), Beijing, China
3. Institute of Software, Chinese Academy of Sciences, Beijing, China
4. University of Chinese Academy of Sciences, Beijing, China
5. Shanghai Jiao Tong University, Shanghai, China
6. Tianjin University, Tianjin, China

## Research contributions

The team studied sky mottling and the halos that can appear around leaves
after smoothing. The [SMSP method](docs/ALGORITHM.md) fits a sky gradient,
blends it through a soft matte, and recovers small gaps between leaves.
The [evaluation protocol](docs/ACCEPTANCE.md) measures open sky, canopy
edges and gaps separately. The study includes 36 controlled image pairs
and ten stress images.

## Software credits

The [Python package](pyproject.toml) credits Yicheng Xu, Muting Wang, and Jiayin Chen
as software authors. See [CITATION.cff](CITATION.cff) for the preferred paper
citation and [CONTRIBUTING.md](CONTRIBUTING.md) for the contribution guide.
