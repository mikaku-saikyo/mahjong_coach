# 何切る研究室

[ブラウザで開く](https://mikaku-saikyo.github.io/mahjong_coach/)

四人麻雀の牌譜を復習するためのツールです。モデルの推論はブラウザ内で行います。画像の読み取り結果は確認してから使用してください。静止画からは履歴を完全には復元できません。画像モードはツモ切りや鳴きの順序を仮定します。実際の手順で検討する場合は自分を actor 0 とした MJAI イベント列を入力してください。

## 推論とライセンス

- [Miai Mahjong by nanomena](https://riichi.miai.moe/)
- [Mikiri v2613](https://github.com/nanomena/mikiri/releases/tag/v2613) の四麻モデル riichi-4p-2613.safetensors を変更せず同梱。[Miai Model License 1.0](docs/ai/MODEL-LICENSE.txt) が適用されます。
- [Mikiri](https://github.com/nanomena/mikiri/tree/5437f90729039208f87f6202024e7c02d82fdf59) の Web SDK と WebAssembly は [MIT](docs/ai/MIKIRI-LICENSE.txt)。ビルド時に em++ と 2 MiB のスタックを指定しています。Bot B、半荘設定を使用します。
- 牌の絵柄は [Miai Riichi Viewer](https://github.com/nanomena/miai-riichi-viewer) 経由の FluffyStuff（CC0）。

配信対象は main の docs/ です。ローカルでは docs/ を HTTP サーバーで配信してください。
