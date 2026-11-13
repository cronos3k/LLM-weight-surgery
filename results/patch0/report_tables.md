- compared tensors: 1199, changed: 70, only-in-official: 0, only-in-huihui: 0
- checkpoint ids: official `d2fd50239bef5281`, huihui `74b9da81eb2738d1`; diff took 173 s

| tensor kind | # changed |
|---|---|
| `mlp.down_proj.weight` | 35 |
| `linear_attn.out_proj.weight` | 26 |
| `self_attn.o_proj.weight` | 9 |

- layers touched: 17–51 (35 layers)

| tensor | shape | n changed | rel ‖ΔW‖ | E(σ1) | E(σ1..4) | proj-fit resid | α | side |
|---|---|---|---|---|---|---|---|---|
| `layers.17.linear_attn.out_proj.weight` | (5120, 6144) | 24510291 | 2.12e-02 | 1.0036 | 1.0037 | 0.075 | 1.300 | output |
| `layers.17.mlp.down_proj.weight` | (5120, 17408) | 68605268 | 1.94e-02 | 1.0170 | 1.0172 | 0.081 | 1.300 | output |
| `layers.18.linear_attn.out_proj.weight` | (5120, 6144) | 24499732 | 2.08e-02 | 1.0033 | 1.0035 | 0.076 | 1.300 | output |
| `layers.18.mlp.down_proj.weight` | (5120, 17408) | 68687156 | 1.94e-02 | 1.0170 | 1.0173 | 0.081 | 1.299 | output |
| `layers.19.mlp.down_proj.weight` | (5120, 17408) | 68370443 | 1.85e-02 | 1.0170 | 1.0172 | 0.085 | 1.300 | output |
| `layers.19.self_attn.o_proj.weight` | (5120, 6144) | 24335741 | 1.99e-02 | 1.0028 | 1.0030 | 0.079 | 1.299 | output |
| `layers.20.linear_attn.out_proj.weight` | (5120, 6144) | 24340381 | 1.95e-02 | 1.0026 | 1.0028 | 0.081 | 1.300 | output |
| `layers.20.mlp.down_proj.weight` | (5120, 17408) | 67936702 | 1.85e-02 | 1.0170 | 1.0172 | 0.085 | 1.300 | output |
| `layers.21.linear_attn.out_proj.weight` | (5120, 6144) | 24158903 | 1.88e-02 | 1.0020 | 1.0022 | 0.084 | 1.300 | output |
| `layers.21.mlp.down_proj.weight` | (5120, 17408) | 67876582 | 1.84e-02 | 1.0170 | 1.0173 | 0.085 | 1.299 | output |
| `layers.22.linear_attn.out_proj.weight` | (5120, 6144) | 24267905 | 1.84e-02 | 1.0016 | 1.0018 | 0.086 | 1.300 | output |
| `layers.22.mlp.down_proj.weight` | (5120, 17408) | 67860961 | 1.82e-02 | 1.0172 | 1.0174 | 0.086 | 1.299 | output |
| `layers.23.mlp.down_proj.weight` | (5120, 17408) | 68149705 | 1.86e-02 | 1.0170 | 1.0173 | 0.085 | 1.299 | output |
| `layers.23.self_attn.o_proj.weight` | (5120, 6144) | 24080843 | 1.91e-02 | 1.0022 | 1.0024 | 0.082 | 1.300 | output |
| `layers.24.linear_attn.out_proj.weight` | (5120, 6144) | 24034339 | 1.86e-02 | 1.0017 | 1.0019 | 0.084 | 1.300 | output |
| `layers.24.mlp.down_proj.weight` | (5120, 17408) | 68079685 | 1.87e-02 | 1.0170 | 1.0172 | 0.084 | 1.300 | output |
| `layers.25.linear_attn.out_proj.weight` | (5120, 6144) | 24090448 | 1.87e-02 | 1.0018 | 1.0021 | 0.084 | 1.300 | output |
| `layers.25.mlp.down_proj.weight` | (5120, 17408) | 68119194 | 1.86e-02 | 1.0168 | 1.0171 | 0.085 | 1.300 | output |
| `layers.26.linear_attn.out_proj.weight` | (5120, 6144) | 24336506 | 1.94e-02 | 1.0025 | 1.0027 | 0.081 | 1.300 | output |
| `layers.26.mlp.down_proj.weight` | (5120, 17408) | 68487680 | 1.93e-02 | 1.0167 | 1.0170 | 0.082 | 1.300 | output |
| `layers.27.mlp.down_proj.weight` | (5120, 17408) | 68670923 | 1.94e-02 | 1.0168 | 1.0170 | 0.081 | 1.300 | output |
| `layers.27.self_attn.o_proj.weight` | (5120, 6144) | 23980415 | 1.86e-02 | 1.0016 | 1.0018 | 0.084 | 1.300 | output |
| `layers.28.linear_attn.out_proj.weight` | (5120, 6144) | 24304804 | 1.96e-02 | 1.0026 | 1.0028 | 0.080 | 1.300 | output |
| `layers.28.mlp.down_proj.weight` | (5120, 17408) | 68589500 | 1.93e-02 | 1.0167 | 1.0169 | 0.081 | 1.300 | output |
| `layers.29.linear_attn.out_proj.weight` | (5120, 6144) | 24181916 | 1.90e-02 | 1.0020 | 1.0022 | 0.083 | 1.300 | output |
| `layers.29.mlp.down_proj.weight` | (5120, 17408) | 68420508 | 1.90e-02 | 1.0166 | 1.0169 | 0.083 | 1.300 | output |
| `layers.30.linear_attn.out_proj.weight` | (5120, 6144) | 24119256 | 1.88e-02 | 1.0018 | 1.0020 | 0.084 | 1.300 | output |
| `layers.30.mlp.down_proj.weight` | (5120, 17408) | 68443561 | 1.93e-02 | 1.0167 | 1.0169 | 0.082 | 1.299 | output |
| `layers.31.mlp.down_proj.weight` | (5120, 17408) | 68753209 | 1.94e-02 | 1.0165 | 1.0167 | 0.081 | 1.299 | output |
| `layers.31.self_attn.o_proj.weight` | (5120, 6144) | 24343341 | 1.96e-02 | 1.0025 | 1.0027 | 0.080 | 1.299 | output |
| `layers.32.linear_attn.out_proj.weight` | (5120, 6144) | 24506151 | 2.09e-02 | 1.0033 | 1.0035 | 0.075 | 1.300 | output |
| `layers.32.mlp.down_proj.weight` | (5120, 17408) | 68764031 | 1.97e-02 | 1.0167 | 1.0169 | 0.080 | 1.299 | output |
| `layers.33.linear_attn.out_proj.weight` | (5120, 6144) | 24384706 | 2.18e-02 | 1.0036 | 1.0038 | 0.072 | 1.300 | output |
| `layers.33.mlp.down_proj.weight` | (5120, 17408) | 68755839 | 2.01e-02 | 1.0166 | 1.0168 | 0.078 | 1.299 | output |
| `layers.34.linear_attn.out_proj.weight` | (5120, 6144) | 24326327 | 2.13e-02 | 1.0035 | 1.0037 | 0.074 | 1.299 | output |
| `layers.34.mlp.down_proj.weight` | (5120, 17408) | 67901436 | 1.93e-02 | 1.0166 | 1.0169 | 0.081 | 1.300 | output |
| `layers.35.mlp.down_proj.weight` | (5120, 17408) | 68154118 | 1.91e-02 | 1.0165 | 1.0167 | 0.082 | 1.300 | output |
| `layers.35.self_attn.o_proj.weight` | (5120, 6144) | 24096749 | 1.99e-02 | 1.0027 | 1.0029 | 0.079 | 1.299 | output |
| `layers.36.linear_attn.out_proj.weight` | (5120, 6144) | 24195425 | 1.90e-02 | 1.0021 | 1.0023 | 0.083 | 1.300 | output |
| `layers.36.mlp.down_proj.weight` | (5120, 17408) | 67906905 | 1.84e-02 | 1.0168 | 1.0171 | 0.085 | 1.300 | output |
| `layers.37.linear_attn.out_proj.weight` | (5120, 6144) | 23902683 | 1.81e-02 | 1.0010 | 1.0012 | 0.086 | 1.300 | output |
| `layers.37.mlp.down_proj.weight` | (5120, 17408) | 68049380 | 1.82e-02 | 1.0170 | 1.0173 | 0.086 | 1.299 | output |
| `layers.38.linear_attn.out_proj.weight` | (5120, 6144) | 23946138 | 1.82e-02 | 1.0012 | 1.0014 | 0.086 | 1.300 | output |
| `layers.38.mlp.down_proj.weight` | (5120, 17408) | 67704811 | 1.79e-02 | 1.0172 | 1.0175 | 0.087 | 1.299 | output |
| `layers.39.mlp.down_proj.weight` | (5120, 17408) | 67773404 | 1.81e-02 | 1.0172 | 1.0174 | 0.087 | 1.300 | output |
| `layers.39.self_attn.o_proj.weight` | (5120, 6144) | 24077610 | 1.85e-02 | 1.0016 | 1.0018 | 0.085 | 1.299 | output |
| `layers.40.linear_attn.out_proj.weight` | (5120, 6144) | 23803062 | 1.77e-02 | 1.0001 | 1.0004 | 0.088 | 1.300 | output |
| `layers.40.mlp.down_proj.weight` | (5120, 17408) | 67822692 | 1.80e-02 | 1.0173 | 1.0175 | 0.087 | 1.300 | output |
| `layers.41.linear_attn.out_proj.weight` | (5120, 6144) | 23933043 | 1.80e-02 | 1.0008 | 1.0011 | 0.087 | 1.300 | output |
| `layers.41.mlp.down_proj.weight` | (5120, 17408) | 67961334 | 1.84e-02 | 1.0170 | 1.0172 | 0.086 | 1.299 | output |
| `layers.42.linear_attn.out_proj.weight` | (5120, 6144) | 24242494 | 1.85e-02 | 1.0016 | 1.0018 | 0.085 | 1.299 | output |
| `layers.42.mlp.down_proj.weight` | (5120, 17408) | 68192046 | 1.87e-02 | 1.0169 | 1.0171 | 0.084 | 1.299 | output |
| `layers.43.mlp.down_proj.weight` | (5120, 17408) | 68063395 | 1.86e-02 | 1.0167 | 1.0170 | 0.085 | 1.300 | output |
| `layers.43.self_attn.o_proj.weight` | (5120, 6144) | 24156494 | 1.88e-02 | 1.0019 | 1.0021 | 0.083 | 1.300 | output |
| `layers.44.linear_attn.out_proj.weight` | (5120, 6144) | 24202204 | 1.87e-02 | 1.0016 | 1.0019 | 0.084 | 1.300 | output |
| `layers.44.mlp.down_proj.weight` | (5120, 17408) | 68117281 | 1.85e-02 | 1.0166 | 1.0169 | 0.085 | 1.300 | output |
| `layers.45.linear_attn.out_proj.weight` | (5120, 6144) | 24098134 | 1.88e-02 | 1.0018 | 1.0020 | 0.084 | 1.300 | output |
| `layers.45.mlp.down_proj.weight` | (5120, 17408) | 68265459 | 1.87e-02 | 1.0167 | 1.0169 | 0.084 | 1.299 | output |
| `layers.46.linear_attn.out_proj.weight` | (5120, 6144) | 24084025 | 1.90e-02 | 1.0019 | 1.0021 | 0.083 | 1.299 | output |
| `layers.46.mlp.down_proj.weight` | (5120, 17408) | 68139579 | 1.87e-02 | 1.0168 | 1.0170 | 0.084 | 1.299 | output |
| `layers.47.mlp.down_proj.weight` | (5120, 17408) | 68124566 | 1.87e-02 | 1.0167 | 1.0169 | 0.084 | 1.299 | output |
| `layers.47.self_attn.o_proj.weight` | (5120, 6144) | 24226864 | 1.89e-02 | 1.0021 | 1.0024 | 0.083 | 1.299 | output |
| `layers.48.linear_attn.out_proj.weight` | (5120, 6144) | 24120308 | 1.96e-02 | 1.0025 | 1.0027 | 0.080 | 1.299 | output |
| `layers.48.mlp.down_proj.weight` | (5120, 17408) | 67984397 | 1.85e-02 | 1.0167 | 1.0169 | 0.085 | 1.299 | output |
| `layers.49.linear_attn.out_proj.weight` | (5120, 6144) | 24061201 | 1.92e-02 | 1.0022 | 1.0024 | 0.082 | 1.300 | output |
| `layers.49.mlp.down_proj.weight` | (5120, 17408) | 68112013 | 1.85e-02 | 1.0168 | 1.0171 | 0.085 | 1.299 | output |
| `layers.50.linear_attn.out_proj.weight` | (5120, 6144) | 24069205 | 1.94e-02 | 1.0023 | 1.0025 | 0.081 | 1.299 | output |
| `layers.50.mlp.down_proj.weight` | (5120, 17408) | 67619678 | 1.81e-02 | 1.0166 | 1.0169 | 0.087 | 1.299 | output |
| `layers.51.mlp.down_proj.weight` | (5120, 17408) | 68114967 | 1.80e-02 | 1.0167 | 1.0169 | 0.087 | 1.299 | output |
| `layers.51.self_attn.o_proj.weight` | (5120, 6144) | 23918695 | 1.78e-02 | 1.0014 | 1.0017 | 0.088 | 1.299 | output |

- mean |cos| between per-tensor directions (off-diagonal): 1.0000
- |cos| of each per-tensor direction with the global top direction: min 1.0000, median 1.0000, max 1.0000
