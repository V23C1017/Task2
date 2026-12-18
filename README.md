# android_battery_monitor
![test](https://github.com/V23C1017/Task2/actions/workflows/ci.yml/badge.svg)

USB 接続した Android 端末（ADB）または iPhone（libimobiledevice）のバッテリー残量、温度、充電状態、および高温警告を取得し、ROS 2 トピックとして配信するパッケージです。

## 必要なソフトウェア
- Ubuntu 24.04 LTS
- ROS 2 Jazzy Jalisco
- Android Debug Bridge (`adb`)（Android 端末を使用する場合）
- `libimobiledevice-utils`（`ideviceinfo`）（iPhone を使用する場合）

## インストール

### 1. リポジトリのクローンとビルド

```bash
$ cd ~/ros2_ws/src
$ git clone https://github.com/V23C1017/Task2.git
$ cd ~/ros2_ws
$ colcon build --packages-select android_battery_monitor
$ source install/setup.bash
```

### 2. 外部ツールのインストールと端末接続手順

#### 【WSL2 (Windows) 環境のみ最初に実施】PowerShell で USB を WSL2 に渡す
ネイティブの Ubuntu を使用している場合は、この手順をスキップして「Android 端末を使用する場合」または「iPhone (iOS) を使用する場合」から始めてください。

Windows 側に USB 接続されたスマートフォンを WSL2（Ubuntu）から認識させるには、事前に `usbipd-win` でデバイスを WSL2 にアタッチする必要があります。

1. Windows のスタートメニューから **PowerShell を「管理者として実行」** し、`usbipd-win` をインストールします（導入済みの場合はスキップ）。

2. インストール後は一度 PowerShell を閉じて再度「管理者として実行」し、接続されている USB デバイス一覧からスマートフォンの `BUSID`（例: `2-6`）を確認します。

```powershell
> usbipd list
```

3. 確認した BUSID を WSL2 にバインド（共有）し、アタッチ（接続）します。
※ `<BUSID>` は記号ごと消して、実際の番号（例: `2-6`）に置き換えてください（< や > を含めて実行すると PowerShell でエラーになります）。

```powershell
> usbipd bind --busid 2-6
> usbipd attach --wsl --busid 2-6
```

※ 再度 `usbipd list` を実行し、該当デバイスの `STATE` が `Attached` になっていれば成功です。

※ Android の USB 接続モード（ファイル転送など）を切り替えた直後やケーブルを抜き差しした後は、`VID:PID` や `STATE` が変わって `WSL2` から外れることがあります。その場合は再度 `usbipd list` で `BUSID` を確認し、`usbipd bind` / `usbipd attach` を実行してください。

#### Android 端末を使用する場合

1. 端末の「設定」→「デバイス情報」→「ビルド番号」を7回タップして「開発者向けオプション」を有効にします。

2. 「設定」→「システム」→「開発者向けオプション」→「USB デバッグ」をオンにします。

3. USB 接続し、端末画面に「USB デバッグを許可しますか？」と表示されたら「許可」をタップします（必要に応じて USB 接続モードを「ファイル転送」に切り替えます）。

4. Ubuntu 側で `adb` をインストールし、認識を確認します。

```bash
$ sudo apt update
$ sudo apt install -y adb
$ adb devices
```

#### iPhone (iOS) を使用する場合

1. USB 接続し、iPhone の画面ロックを解除して「このコンピュータを信頼」をタップします。

2. Ubuntu 側で `libimobiledevice-utils` をインストールし、`usbmuxd` を起動して認識を確認します。

```bash
$ sudo apt update
$ sudo apt install -y libimobiledevice-utils
$ sudo usbmuxd
$ ideviceinfo -q com.apple.mobile.battery
```

※ `ERROR: No device found!` と表示される場合は、`sudo killall usbmuxd && sudo usbmuxd -f -v` でログを確認しながら起動し、別ターミナルから `ideviceinfo -q com.apple.mobile.battery` を再実行してください。

※ iPhone の場合、標準の `ideviceinfo` ではバッテリー温度が取得できないため、`temperature_c` には `-1.0`、`overheat_warning` には `false` を配信します。

#### WSL2 (Windows) 環境を使用する場合の補足（PowerShell 操作）

Windows 側の USB デバイスを WSL2 に渡すには、Windows の管理者 PowerShell で `usbipd-win` を使用します。

Windows のスタートメニューから **PowerShell を「管理者として実行」** し、`usbipd-win` をインストールします（導入済みの場合はスキップ）。

```powershell
> winget install --interactive --exact dorssel.usbipd-win
```

1. インストール後は一度 PowerShell を閉じて再度「管理者として実行」し、接続されている USB デバイス一覧からスマートフォンの `BUSID`（例: 2-6）を確認します。

```powershell
> usbipd list
```

2. 確認した BUSID を WSL2 にバインド（共有）し、アタッチ（接続）します。

※ <BUSID> は記号ごと消して、実際の番号（例: 2-6）に置き換えてください

```powershell
> usbipd bind --busid <BUSID>
> usbipd attach --wsl --busid <BUSID>
```

※ Android の USB 接続モード（ファイル転送など）を切り替えた直後やケーブルを抜き差しした後は、`VID:PID` や `STATE` が変わって WSL2 から外れることがあります。その場合は再度 `usbipd list` で `BUSID` を確認し、`usbipd bind / usbipd attach` を実行してください。

## 使用方法

### ノードの起動

デフォルト設定（device_type:=auto で Android → iPhone の順に自動判別）で起動します。

```bash
$ ros2 run android_battery_monitor battery_node
```

パラメータ（引数）を指定して起動する場合:

```bash
$ ros2 run android_battery_monitor battery_node --ros-args -p device_type:=ios -p publish_rate_sec:=1.0 -p overheat_threshold_c:=38.0 -p device_serial:=""
```

各引数の説明:

- device_type（文字列、デフォルト: "auto"）: 取得対象の端末種別を指定します（auto / android / ios）。

- publish_rate_sec（浮動小数点数、デフォルト: 2.0）: トピックを配信する間隔を秒単位で指定します。

- overheat_threshold_c（浮動小数点数、デフォルト: 40.0）: 高温警告（/android_battery/overheat_warning）を true にする温度のしきい値（℃）です。

- device_serial（文字列、デフォルト: ""）: 複数端末を接続している場合に、対象端末のシリアル番号（Android）または UDID（iPhone）を指定します。

### トピックの確認

別ターミナルで以下のコマンドを実行し、配信されているデータを確認します。

```bash
$ ros2 topic echo /android_battery/level
$ ros2 topic echo /android_battery/temperature_c
$ ros2 topic echo /android_battery/status
$ ros2 topic echo /android_battery/overheat_warning
```
## ノードとトピック

adb shell dumpsys battery または ideviceinfo -q com.apple.mobile.battery の出力を定期的に読み取り、以下のトピックを配信します。

| トピック名 | メッセージ型 | 内容 |
| --- | --- | --- |
| `/android_battery/level` | `std_msgs/msg/Int32` | バッテリー残量 (%) |
| `/android_battery/temperature_c` | `std_msgs/msg/Float32` | バッテリー温度 (℃)。iPhone で取得不可時は `-1.0` |
| `/android_battery/status` | `std_msgs/msg/String` | 充電状態 (`charging`, `discharging`, `full`, `not_charging`, `unknown`) |
| `/android_battery/overheat_warning` | `std_msgs/msg/Bool` | 温度がしきい値以上なら `true` |

## テスト

```bash
$ cd ~/ros2_ws
$ colcon test --packages-select android_battery_monitor
$ colcon test-result --verbose
```

## ライセンス
- このソフトウェアパッケージは、3条項BSDライセンスの下、再頒布および使用が許可されます。
- © 2026 YUKIFUMIITOHIYA
