# 카드 교환 전략 연구

[전체 연구 주제와 교환 004 후보](research-topics.md#교환-004에서-구분할-후보)

[ExchangeBot](../src/exchange_candidate.py)은 기존 GrandBot의 그랜드 선언과 BaselineBot의 스몰 선언·플레이를 상속한다. 교환은 14장 분배 후 첫 스몰 선언이 공개된 시점에 결정한다. 네 자리의 선택이 동시에 적용되고 이후 스몰 선언 기회가 다시 열린다.

## 채택한 규칙

개가 없거나 파트너가 선언했으면 기존 교환을 유지한다. 개가 있고 파트너가 미선언이면 다음과 같이 바꾼다.

| 상황 | 오른쪽 | 파트너 | 왼쪽 |
|---|---|---|---|
| 본인이 선언함 | 최저 일반 카드 | 개 | 두 번째로 낮은 일반 카드 |
| 본인도 미선언 | 최저 일반 카드 | 최고 일반 카드 | 개 |

오른쪽에 전달한 숫자와 새의 소원 규칙은 유지한다. 실전 봇은 자기 손패와 공개 선언만 참조한다. [고정 비교 봇](baseline.md)은 기존 연구를 재현할 수 있도록 유지했다.

## 결과와 한계

- [001 족보 보존](../experiments/exchange/001/notes.md)에서 폭탄 보존의 독립 검증 평균은 −0.03점이었다. 페어·트리플과 연속 족보 보존 후보는 개발에서 선택되지 않았다.
- [002 낮은 카드 유지](../experiments/exchange/002/notes.md)에서 보존한 낮은 페어 493개 중 283개가 트리플 이상으로 발전했다. 전체 점수 차를 높이지 못해 채택하지 않았다.
- [003 선언 지원](../experiments/exchange/003/notes.md)에서 선언 상태에 따라 개를 전달한 후보가 독립 분배 10,000개에서 라운드당 팀 점수 차를 평균 +8.03점 높였다. 변경된 행동이 같은 후보들은 시드 안에서 결과를 공유했다. 대상 좌석은 시드별로 순환하며 한 분배에서 한 자리만 교체했다.

## 실행

`just simulate round 8 3160000 4 exchange grand`로 새 교환 봇과 기존 그랜드 봇을 비교할 수 있다. 이 명령은 시드마다 네 좌석을 각각 교체한다. 위 연구의 한 시드 한 자리 방식은 아래 명령으로 재현한다.

기록 파일이 없는 별도 작업 사본에서 저장소 루트 기준으로 실행한다. 검증은 개발에서 양수 후보가 있을 때만 허용된다. 동일한 검증 시드를 후속 정책 선택에 재사용하지 않는다.

```bash
just test
nix develop --command env PYTHONPATH=. python3 -B -m unittest discover -s experiments/exchange/001
nix develop --command env PYTHONPATH=. python3 -B experiments/exchange/001/run.py dev
nix develop --command env PYTHONPATH=. python3 -B experiments/exchange/001/run.py holdout
nix develop --command env PYTHONPATH=.:experiments/exchange/001 python3 -B experiments/exchange/002/experiment.py dev
nix develop --command env PYTHONPATH=.:experiments/exchange/001 python3 -B experiments/exchange/002/received.py
nix develop --command env PYTHONPATH=.:experiments/exchange/001 python3 -B experiments/exchange/003/experiment.py dev
nix develop --command env PYTHONPATH=.:experiments/exchange/001 python3 -B experiments/exchange/003/experiment.py holdout
```

원본 JSON의 rows는 하나라도 선택이 다른 시드만 저장한다. 각 항목은 오른쪽·파트너·왼쪽 카드와 AC·BD 점수 순서다. 보존 규칙 구현은 각 실험 폴더에 남겼다. 기존 그랜드 핸드레인지의 교환 정책은 바뀌지 않았으므로 새 정책에서 같은 기대값을 가정하지 않는다.

## 교환 004 — 상대 선언 견제

[TargetingBot](../src/targeting.py)은 개를 보유하고 상대가 교환 전에 선언하면 그 상대에게 개를 우선 전달한다. 상대가 둘 다 선언하면 그랜드를 우선하고 동률이면 왼쪽을 고른다. 이미 다른 사람에게 개를 주려던 경우 전달 카드를 맞바꾼다. 그 외에는 ExchangeBot을 따른다.

[독립 검증](../experiments/exchange/004/notes.md)에서 한 자리만 바꿨을 때 전체 평균 +0.621점으로 채택했다. 변경된 583건은 모두 스몰 선언이었다. `just simulate round 8 3196000 4 targeting grand`로 실행한다. 이 명령은 GrandBot과 비교하므로 004의 ExchangeBot 대비 효과와는 비교 대상이 다르다.

[교환 005](../experiments/exchange/005/notes.md)에서 상대가 그랜드를 선언하고 본인이 개를 보유한 분배 1,200개를 별도로 검증했다. 이 조건에서 평균 +25.97점으로 직접 전달을 지지했다. 전체 자연 분배에 대한 평균은 아니다.
