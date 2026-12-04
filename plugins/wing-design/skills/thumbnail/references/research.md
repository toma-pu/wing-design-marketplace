# 参考を見比べる手順

作業フォルダに `refs/` を作り、3種類の一覧画像を作って **必ず Read で見る**。

## A. トレース元（伸びる型の根拠）
- 依頼者の参考サムネ（画像）→ そのまま見る
- YouTube の URL → `python3 $SK/scripts/thumbkit.py yt refs/trace.jpg URL1 URL2 ...`（タイトル・チャンネル名も返る）
- 案件ルールの「参考サムネ/」フォルダの画像・「採用サムネ/」→ stage して見る
見るポイント：構図（人物の位置・大きさ）／文字の段数と字数／強調色／フォントの太さ・種類（ゴシック・明朝・筆）／図解や矢印の有無

## B. 競合（埋もれないか）
- 案件ルールの「競合チャンネル」→ チャンネルIDが書いてあれば `thumbkit.py channel refs/rival.jpg UCxxxx --top 8`
- ID がなく @名前 の URL だけなら、WebFetch でそのページを開いて「UC で始まるチャンネルID」を聞き、分かったら ルール.md に書き足す（次回から速い）
- 取れなければ、競合の人気動画 URL を yt コマンドで集める
見るポイント：競合で多い色・構図。同じ一覧に並んだとき、こちらが目立つ差（色・人物の大きさ・言葉の切り口）を1つ決める

## C. ギャラリー（今のデザイン水準）
`thumbkit.py gallery refs/gallery --genre <ジャンル> --n 20`
ジャンル（--genre）：business-education（ビジネス・教養）／finance-law-insurance（お金・投資）／beauty-fashion（美容）／hospital-medical（健康・医療）／baby-child-kids-education（子育て・教育）／cooking-gourmet（料理）／vlog／entertainment／interview／review-introduction-commentary（レビュー・解説）／web-it-tech／life-miscellaneousgoods-interior（暮らし）／travel-sightseeing／sport-health
テイスト（--taste、ジャンルの代わり）：simple／pop-lively（にぎやか）／cool-handsome／cleanliness-trust（清潔感・信頼感）／relaxed-gentle-casual（穏やか）／font（文字メイン）
見るポイント：文字組みの丁寧さ（字間・行間・大小のメリハリ）、余白、色数。**デザインの水準の確認用**で、構図の正解はトレース元を優先する

## まとめ方
見終わったら、作る前に3行で：
1. 型：〇〇（トレース元の△△と同じ構図）
2. 変える点：〇〇（依頼者の指示／競合と差をつける点）
3. 色・フォント：〇〇
