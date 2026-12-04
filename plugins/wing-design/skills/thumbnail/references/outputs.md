# 納品のしかた（調整できる形で渡す）

build 後の `out/` には次がある：`確認用.png`／`確認用_縮小チェック.png`／`Canva取り込み用.pptx`／`canvas/project/`（Main.dc.html・canvas.json）／`canvas/assets_to_upload.json`

## 1. Claude のキャンバスに出す（メインの調整場所）
artifact のツール（名前が `mcp__claude-artifacts__` で始まるもの、または `Artifact`）を使う。
1. 種類の一覧（list_types）で「Design」の slug を確かめる
2. 新しいサムネなら create_from_type（slug=Design, title=spec の title）。**修正のときは前回のキャンバスを使う**（slug を `3_完成/サムネ/キャンバス.txt` に控えておく）
3. `assets_to_upload.json` の画像を upload_asset でアップロードし、返ってきた url を `{キー: url}` の JSON にして保存 → `thumbkit.py canvas-fill out/ 対応表.json`（missing が空であること）
4. publish_files（mode "patch"）で `project/canvas.json` と `project/Main.dc.html` を送る（修正のときは Main.dc.html だけ。送る前に list_files で今の版を確かめ、依頼者が手で直していたら上書きせずに相談する）
5. キャンバスのリンクを控える（`キャンバス.txt` に slug と URL）
キャンバスでは、文字のダブルクリックで打ち替え、右のパネルでサイズ・色、ドラッグで移動、書き出しから PNG 保存・Canva へ送るができる。
artifact のツールが無い環境では、確認用.png とパワポだけで納品し、その旨を一言伝える。

## 2. Canva 用パワポを渡す
`Canva取り込み用.pptx` を `動画名_サムネ_Canva取り込み用.pptx` にコピーして SendUserFile で送る。
伝えること（毎回1行で）：「Canva では縁取りが外れるので、上下の文字を選んで エフェクト→袋文字 で付け直してください」

## 3. 案件フォルダに保存する
`project-folder.md` の保存先（`<動画フォルダ>/3_完成/サムネ/`）へ device_commit_files で書き込む：
確認用.png（→ `サムネ.png`）／Canva取り込み用.pptx／spec.json／人物・背景の素材／キャンバス.txt
（/mnt/user-data/outputs/ に一度コピーしてから commit する）

## 4. 報告（5行以内）
1. 型と変えた点 2. 文言 3. 確認してほしい点 4. キャンバスで直せること 5. Canva で仕上げる場合の袋文字
