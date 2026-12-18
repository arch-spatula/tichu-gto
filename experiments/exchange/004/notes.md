# 교환 004 — 상대 선언자에게 개 전달

[계획](plan.md) · [개발](dev.json) · [검증](holdout.json) · [채택 정책](../../../src/targeting.py)

개발 6,000개 분배에서 기준 A 대비 B(직접)는 +1.043점, C(우리 팀 미선언 시 직접)는 +0.720점, D(그랜드만)는 변경 0건, E(상대 선언자의 파트너)는 −1.952점이었다. B를 고정했다. D는 평가할 변화가 없어 판단할 수 없다.

독립 검증 16,000개 중 개가 있고 상대 선언이 공개된 경우는 1,146건이었다. 563건은 A도 이미 같은 상대에게 개를 줬다. 실제 변경 583건 중 오른쪽 전달 538건, 왼쪽 45건이었다. 나머지 시드도 변화 0으로 포함한 전체 평균 개선은 **+0.621점**(95% 근사 구간 +0.056~+1.186점)으로 채택했다.

| 변경된 583개 분배 | A | B |
|---|---:|---:|
| 선택된 상대 스몰 성공 | 306 (52.49%) | 167 (28.64%) |
| 확정된 상대 평균 순위 | 1.58 | 2.26 |
| 원투로 상대 순위 미정 | 59 | 66 |
| 우리 팀 원투 | 59 | 66 |
| 교환 봇이 직접 지정한 소원 | 121 | 9 |

모든 변경 사례에서 대상은 스몰 선언자였다. 오른쪽에 개를 주면 기존 봇의 새 소원 규칙에 사용할 일반 숫자가 사라진다. 결과에는 이 영향과 카드 교체 효과가 함께 포함된다. 이 비교는 그랜드의 효과를 별도로 입증하지 못한다.

기준 봇은 그대로 유지했다. 시뮬레이션에는 targeting으로 등록했다. 결과 파일을 제외한 별도 작업 사본에서 다음 순서로 재현한다.

```bash
just test
nix develop --command env PYTHONPATH=.:experiments/exchange/001 python3 -B -m unittest discover -s experiments/exchange/004
nix develop --command env PYTHONPATH=.:experiments/exchange/001 python3 -B experiments/exchange/004/experiment.py dev
nix develop --command env PYTHONPATH=.:experiments/exchange/001 python3 -B experiments/exchange/004/experiment.py holdout
```
