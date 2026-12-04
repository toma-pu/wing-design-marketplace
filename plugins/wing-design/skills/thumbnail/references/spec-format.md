# 設計図（spec.json）の書き方

1つの設計図から「確認用PNG」「Claudeのキャンバス」「Canva用パワポ」が同時にできる。3つは必ず同じ見た目になる。
座標は 1280×720 の px。`layers` は **後ろから前の順**。画像のパス（src）は spec.json からの相対パスでよい。

## 全体
```json
{
  "title": "案件名 動画の要約（キャンバスの名前になる）",
  "size": [1280, 720],
  "font": "noto-black",
  "background": {"src": "bg.jpg", "shade_bottom": 0.55, "shade_height": 160},
  "layers": [ ... ]
}
```
- background.src がないときは `"color": "#1a1a1a"` で単色
- shade_bottom：下の暗い帯の濃さ（0〜1。0 で無し）。下段の文字を読みやすくする

## レイヤーの種類
| type | 必須 | 任意 | 用途 |
|---|---|---|---|
| text | x, y, w, align, runs（または lines） | font, rotate, tracking, line_gap, name | 文字1行（lines で複数行）。**1行＝1レイヤー** |
| person | src, x, y, h | silhouette, name | 切り抜いた人物。silhouette が後ろの形（フチ）を別パーツで作る |
| ellipse / rect | x, y, w, h | fill, stroke, stroke_w, radius(rect), name | 図解の丸・帯・座布団 |
| image | src, x, y, w か h | name | 依頼者のイラスト・ロゴ・アイコン |
| arrow | x, y, w, h | d（SVGのパス）, color, outline, width, name | 矢印。d がなければ右上→左下のカーブ |

### text の runs（1行の中の語ごとの見た目）
```json
{"t": "自作自演", "size": 118, "color": "#e60023", "stroke": "#ffffff", "stroke_w": 8, "shadow": "#111111", "shadow_y": 8, "margin_left": -20}
```
- stroke_w は見える縁取りの太さ（px）。大きい文字で 7〜9、図解の中は 0〜4
- shadow は真下にずらした影の色。立体感が出る
- align：left（x から右へ）／right（x+w で右揃え）／center（x〜x+w の中央）
- w は余裕を持って広く取る（文字の幅ぴったりにしない）
- 複数行は `"lines": [[runs...], [runs...]]`、行間は line_gap（1.0〜1.15）

### person の silhouette（人物の後ろの形）
`{"grow": 8, "color": "#ffffff", "shadow": true}` … 白フチ。黒フチは color を #111111、光らせたいときは明るい色＋太め（grow 14〜20）。不要なら `"silhouette": null`

## 型の例（案件ルールに型があればそちらを優先）
### 型A：上下2段＋人物左＋図解右（解説・自己啓発）
- 上段 text：x 40, y 22, w 1212, align right, size 110〜120
- 下段 text：x 0, y 585, w 1280, align center, size 100〜115（補助語 80〜90）／background.shade_bottom 0.55
- person：x -40, y 90, h 640
- 図解：ellipse 3つを中心 x≈820 に重ね、各段の文字を text(center, w 600) で置く。arrow と「ココが重要」を右下寄り（ただし x1100以降・y640以降は避ける）
### 型B：人物右・大文字左に縦積み（ビジネス・ノウハウ）
- person：x 700, y 60, h 680
- text（lines 3行）：x 40, y 60, w 720, align left、1行目 90px（前置き）・2行目 150px（強調）・3行目 110px
- 左下に rect の帯（fill #ffe100）＋その上に短い text（数字・実績）
### 型C：文字メイン（人物なし・リスト系）
- 中央に rect の座布団（fill #ffffff, radius 24）→ その上に text 2〜3行（center）
- 背景はぼかし写真か単色＋shade_bottom 0

## 作業の流れ
1. 型を決めて spec.json を書く
2. `thumbkit.py build spec.json out/`
3. `out/確認用_縮小チェック.png` を見る → house-rules のセルフチェック → spec を直して再 build

## 実例
`references/example-spec-トーマスピ.json`（トーマスピ「自作自演が腑に落ちない本当の理由」）。型Aの数値の参考にする。
