import os
import time
import asyncio
import discord
from discord.ext import commands
import yt_dlp

TOKEN = "MTUwODA1NzMyMzkzNzk5Mjg5Ng.G-y0bA.S7T8iCT7LN5LFwcwiNqMdDcgu3dymg1RL9BsfM"

intents = discord.Intents.default()
intents.message_content = True

bot = commands.Bot(command_prefix="!", intents=intents)

# 同時実行
semaphore = asyncio.Semaphore(2)

# 履歴
history = []

# キャッシュ
CACHE_DIR = "cache"
os.makedirs(CACHE_DIR, exist_ok=True)

# 制限
MAX_DURATION = 600
MAX_SIZE_MB = 9

# 起動時掃除
for file in os.listdir():

    if (
        file.endswith(".mp3")
        and not file.startswith("cache")
    ):
        try:
            os.remove(file)
        except:
            pass

@bot.event
async def on_ready():

    print(f"ログイン: {bot.user}")

    try:
        synced = await bot.tree.sync()
        print(f"スラッシュ同期: {len(synced)}")

    except Exception as e:
        print(e)

# 履歴
@bot.tree.command(
    name="history",
    description="変換履歴"
)
async def history_cmd(
    interaction: discord.Interaction
):

    if not history:

        await interaction.response.send_message(
            "履歴なし"
        )

        return

    text = ""

    for item in history[-10:][::-1]:

        text += (
            f"{item['user']} - "
            f"{item['title']} "
            f"({item['time']}秒)\n"
        )

    await interaction.response.send_message(text)

# ステータス
@bot.tree.command(
    name="status",
    description="Bot状態"
)
async def status_cmd(
    interaction: discord.Interaction
):

    await interaction.response.send_message(

        f"稼働中\n"
        f"履歴数: {len(history)}\n"
        f"キャッシュ数: "
        f"{len(os.listdir(CACHE_DIR))}"

    )

# MP3変換
@bot.tree.command(
    name="mp3",
    description="YouTubeをMP3変換"
)
async def mp3(
    interaction: discord.Interaction,
    url: str
):

    # YouTube限定
    if (
        "youtube.com" not in url
        and "youtu.be" not in url
    ):

        await interaction.response.send_message(
            "YouTubeリンクのみ対応"
        )

        return

    async with semaphore:

        start = time.time()

        await interaction.response.send_message(
            "ダウンロード中..."
        )

        try:

            # 情報取得
            with yt_dlp.YoutubeDL({
                'quiet': True,
                'noplaylist': True
            }) as ydl:

                info = ydl.extract_info(
                    url,
                    download=False
                )

            duration = info["duration"]

            # 時間制限
            if duration > MAX_DURATION:

                await interaction.followup.send(
                    "10分以上の動画は不可"
                )

                return

            video_id = info["id"]

            cache_file = (
                f"{CACHE_DIR}/"
                f"{video_id}.mp3"
            )

            # キャッシュ
            if os.path.exists(cache_file):

                await interaction.followup.send(

                    content=(
                        f"キャッシュ送信\n"
                        f"実行者: "
                        f"{interaction.user.mention}"
                    ),

                    file=discord.File(cache_file)

                )

                return

            # 音質自動調整
            quality = "192"

            if duration > 300:
                quality = "128"

            if duration > 480:
                quality = "96"

            ydl_opts = {

                'format': 'bestaudio/best',

                'outtmpl': '%(title)s.%(ext)s',

                'noplaylist': True,

                # 高速化
                'concurrent_fragment_downloads': 4,

                'windowsfilenames': True,

                'postprocessors': [{
                    'key': 'FFmpegExtractAudio',
                    'preferredcodec': 'mp3',
                    'preferredquality': quality,
                }],

                'quiet': True
            }

            # DL
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:

                info = ydl.extract_info(
                    url,
                    download=True
                )

                title = info["title"]

                filename = ydl.prepare_filename(info)

                mp3_file = (
                    filename.rsplit(".", 1)[0]
                    + ".mp3"
                )

            # サイズ
            size_mb = (
                os.path.getsize(mp3_file)
                / 1024
                / 1024
            )

            if size_mb > MAX_SIZE_MB:

                os.remove(mp3_file)

                await interaction.followup.send(
                    "サイズ超過"
                )

                return

            # キャッシュ保存
            os.rename(mp3_file, cache_file)

            end = time.time()

            convert_time = round(
                end - start,
                2
            )

            # 履歴
            history.append({

                "user": str(interaction.user),

                "title": title,

                "time": convert_time

            })

            if len(history) > 50:
                history.pop(0)

            embed = discord.Embed(

                title="MP3変換完了",

                description=(

                    f"実行者: "
                    f"{interaction.user.mention}\n"

                    f"タイトル: {title}\n"

                    f"変換時間: "
                    f"{convert_time}秒\n"

                    f"音質: "
                    f"{quality}kbps\n"

                    f"サイズ: "
                    f"{round(size_mb, 2)}MB"

                ),

                color=0x2b2d31

            )

            await interaction.followup.send(

                embed=embed,

                file=discord.File(cache_file)

            )

        except Exception as e:

            await interaction.followup.send(
                f"エラー: {e}"
            )

bot.run(TOKEN)