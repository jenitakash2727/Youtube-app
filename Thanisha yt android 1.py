from kivymd.app import MDApp
from kivymd.uix.boxlayout import MDBoxLayout
from kivymd.uix.card import MDCard
from kivymd.uix.textfield import MDTextField
from kivymd.uix.button import MDRaisedButton
from kivymd.uix.label import MDLabel
from kivymd.uix.progressbar import MDProgressBar
from kivymd.uix.dialog import MDDialog
from kivymd.uix.toolbar import MDTopAppBar
from kivymd.uix.screen import MDScreen
from kivymd.uix.screenmanager import MDScreenManager
from kivymd.uix.list import MDList, OneLineIconListItem, IconLeftWidget
from kivymd.uix.scrollview import MDScrollView
from kivy.clock import Clock
from kivy.metrics import dp
from kivy.core.window import Window
from kivy.uix.widget import Widget
from kivy.properties import StringProperty, ListProperty, NumericProperty, BooleanProperty
from kivy.core.image import Image as CoreImage
from kivy.graphics import Color, Ellipse, Rectangle, PushMatrix, PopMatrix
from kivy.animation import Animation

import requests
import threading
import os
import re
import yt_dlp
import tempfile
import json
from urllib.parse import parse_qs, urlparse

os.environ["JAVA_HOME"] = "/usr/lib/jvm/java-11-openjdk-amd64"
os.environ["PATH"] = f"{os.environ['JAVA_HOME']}/bin:{os.environ['PATH']}"


class CircularAvatarImage(Widget):
    source = StringProperty('')
    border_color = ListProperty([1, 1, 1, 1])
    border_width = NumericProperty(dp(4))

    def on_source(self, instance, value):
        self.bind(size=self.update_canvas, pos=self.update_canvas)
        self.update_canvas()

    def on_size(self, *args):
        self.update_canvas()

    def on_pos(self, *args):
        self.update_canvas()

    def update_canvas(self, *args):
        if self.canvas is None:
            return

        self.canvas.clear()
        if not self.source:
            return

        with self.canvas:
            min_dim = min(self.width, self.height)
            x = self.x + (self.width - min_dim) / 2
            y = self.y + (self.height - min_dim) / 2
            size = min_dim

            Color(*self.border_color)
            Ellipse(pos=(x, y), size=(size, size))

            try:
                texture = CoreImage(self.source).texture
            except Exception as e:
                print(f"Error loading image texture: {e}")
                return

            inner_x = x + self.border_width
            inner_y = y + self.border_width
            inner_size = size - (self.border_width * 2)

            if inner_size <= 0:
                return

            PushMatrix()
            Color(0, 0, 0, 0)  # Transparent color for stencil
            Ellipse(pos=(inner_x, inner_y), size=(inner_size, inner_size))

            Color(1, 1, 1, 1)  # Full opaque for image
            Rectangle(texture=texture, pos=(inner_x, inner_y), size=(inner_size, inner_size))
            PopMatrix()


class WelcomeScreen(MDScreen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.name = "welcome"

        main_layout = MDBoxLayout(
            orientation="vertical",
            spacing=dp(20),
            padding=dp(30)
        )

        logo_card = MDCard(
            orientation="vertical",
            padding=dp(20),
            spacing=dp(10),
            elevation=4,
            radius=[dp(25), ],
            size_hint_y=0.7,
            md_bg_color=[0.25, 0.32, 0.71, 1]
        )

        self.avatar_image = CircularAvatarImage(
            source="thanisha_logo.jpg",
            size_hint=(0.7, None),
            height=dp(300),
            pos_hint={'center_x': 0.5},
            border_color=[1, 1, 1, 1],
            border_width=dp(4)
        )
        logo_card.add_widget(self.avatar_image)

        app_name = MDLabel(
            text="Thanisha YT",
            halign="center",
            theme_text_color="Custom",
            text_color=[1, 1, 1, 1],
            pos_hint={'center_x': 0.5},
            font_style="H4",
            bold=True
        )
        logo_card.add_widget(app_name)

        tagline = MDLabel(
            text="Premium YouTube Downloader",
            halign="center",
            theme_text_color="Custom",
            text_color=[0.9, 0.9, 0.9, 1],
            font_style="Subtitle1"
        )
        logo_card.add_widget(tagline)

        main_layout.add_widget(logo_card)

        welcome_text = MDLabel(
            text="Download YouTube videos & music in high quality",
            halign="center",
            theme_text_color="Secondary",
            size_hint_y=0.2
        )
        main_layout.add_widget(welcome_text)

        next_btn = MDRaisedButton(
            text="Get Started →",
            size_hint_y=None,
            height=dp(50),
            md_bg_color=[0.25, 0.32, 0.71, 1],
            elevation=2
        )
        next_btn.bind(on_press=self.go_to_download)
        main_layout.add_widget(next_btn)

        self.add_widget(main_layout)

    def go_to_download(self, instance):
        self.manager.current = "download"


class DownloadScreen(MDScreen):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.name = "download"
        self.dialog = None
        self.video_data = None
        self.downloading = False
        self.current_error = ""
        self.current_video_url = ""
        self.search_results = []

        main_layout = MDBoxLayout(
            orientation="vertical",
            spacing=0
        )

        # SEARCH BAR AT THE VERY TOP - BEFORE APP BAR
        search_bar_card = MDCard(
            orientation="horizontal",
            padding=dp(10),
            spacing=dp(10),
            elevation=2,
            radius=[0, 0, dp(12), dp(12)],
            size_hint_y=None,
            height=dp(70),
            md_bg_color=[0.95, 0.95, 0.95, 1]
        )

        # Search input field
        self.search_input = MDTextField(
            hint_text="Search YouTube or paste URL...",
            mode="rectangle",
            icon_left="magnify",
            size_hint_x=0.75,
            size_hint_y=None,
            height=dp(50),
            line_color_focus=[0.25, 0.32, 0.71, 1]
        )
        self.search_input.bind(on_text_validate=self.on_search_enter)
        search_bar_card.add_widget(self.search_input)

        # Search button
        self.search_btn = MDRaisedButton(
            text="GO",
            size_hint_x=0.25,
            size_hint_y=None,
            height=dp(50),
            md_bg_color=[0.25, 0.32, 0.71, 1],
            elevation=2
        )
        self.search_btn.bind(on_press=self.on_search_enter)
        search_bar_card.add_widget(self.search_btn)

        main_layout.add_widget(search_bar_card)

        app_bar = MDTopAppBar(
            title="Thanisha YT Downloader",
            elevation=2,
            md_bg_color=[0.25, 0.32, 0.71, 1],
            left_action_items=[["arrow-left", lambda x: self.go_back()]]
        )
        main_layout.add_widget(app_bar)

        content = MDBoxLayout(
            orientation="vertical",
            spacing=dp(15),
            padding=dp(15)
        )

        # URL Input Section (initially hidden)
        self.url_section = MDCard(
            orientation="vertical",
            padding=dp(15),
            spacing=dp(10),
            elevation=2,
            radius=[dp(12), ],
            size_hint_y=None,
            height=0,
            opacity=0
        )

        url_title = MDLabel(
            text="📺 Or paste YouTube URL directly",
            halign="center",
            theme_text_color="Primary",
            font_style="Subtitle1",
            size_hint_y=None,
            height=dp(30)
        )
        self.url_section.add_widget(url_title)

        self.url_input = MDTextField(
            hint_text="https://www.youtube.com/watch?v=...",
            mode="rectangle",
            icon_left="youtube",
            size_hint_y=None,
            height=dp(50)
        )
        self.url_section.add_widget(self.url_input)

        url_buttons_layout = MDBoxLayout(
            orientation="horizontal",
            spacing=dp(10),
            size_hint_y=None,
            height=dp(50)
        )

        self.toggle_url_btn = MDRaisedButton(
            text="Hide URL Field",
            size_hint_x=0.5,
            size_hint_y=None,
            height=dp(45)
        )
        self.toggle_url_btn.bind(on_press=self.toggle_url_section)

        self.fetch_btn = MDRaisedButton(
            text="FETCH VIDEO",
            size_hint_x=0.5,
            size_hint_y=None,
            height=dp(45),
            md_bg_color=[0.25, 0.32, 0.71, 1]
        )
        self.fetch_btn.bind(on_press=self.fetch_video_info)

        url_buttons_layout.add_widget(self.toggle_url_btn)
        url_buttons_layout.add_widget(self.fetch_btn)
        self.url_section.add_widget(url_buttons_layout)

        content.add_widget(self.url_section)

        # Progress Bar
        self.progress_bar = MDProgressBar(
            value=0,
            size_hint_y=None,
            height=dp(8),
            opacity=0
        )
        content.add_widget(self.progress_bar)

        # Search Results Section
        self.results_section = MDCard(
            orientation="vertical",
            padding=dp(15),
            spacing=dp(10),
            elevation=2,
            radius=[dp(12), ],
            size_hint_y=None,
            height=0,
            opacity=0
        )

        results_title = MDLabel(
            text="🔍 Search Results",
            halign="center",
            theme_text_color="Primary",
            font_style="H6",
            bold=True,
            size_hint_y=None,
            height=dp(40)
        )
        self.results_section.add_widget(results_title)

        self.results_scroll = MDScrollView(
            size_hint_y=None,
            height=0
        )
        self.results_list = MDList()
        self.results_scroll.add_widget(self.results_list)
        self.results_section.add_widget(self.results_scroll)

        content.add_widget(self.results_section)

        # Video Info Section
        self.info_card = MDCard(
            orientation="vertical",
            padding=dp(15),
            spacing=dp(10),
            elevation=2,
            radius=[dp(12), ],
            size_hint_y=None,
            height=0,
            opacity=0
        )

        self.video_title = MDLabel(
            text="",
            halign="center",
            theme_text_color="Primary",
            font_style="H6",
            size_hint_y=None,
            height=dp(60)
        )
        self.info_card.add_widget(self.video_title)

        self.video_author = MDLabel(
            text="",
            halign="center",
            theme_text_color="Secondary",
            size_hint_y=None,
            height=dp(30)
        )
        self.info_card.add_widget(self.video_author)

        content.add_widget(self.info_card)

        # Download Options
        self.options_card = MDCard(
            orientation="vertical",
            padding=dp(15),
            spacing=dp(10),
            elevation=2,
            radius=[dp(12), ],
            size_hint_y=None,
            height=0,
            opacity=0
        )

        options_title = MDLabel(
            text="📥 Download Options",
            halign="center",
            theme_text_color="Primary",
            font_style="H6",
            bold=True
        )
        self.options_card.add_widget(options_title)

        type_layout = MDBoxLayout(
            orientation="horizontal",
            spacing=dp(10),
            size_hint_y=None,
            height=dp(50)
        )

        self.music_btn = MDRaisedButton(
            text="🎵 MUSIC (MP3)",
            size_hint_x=0.5,
            size_hint_y=None,
            height=dp(45)
        )
        self.music_btn.bind(on_press=lambda x: self.show_music_options())

        self.video_btn = MDRaisedButton(
            text="🎬 VIDEO (MP4)",
            size_hint_x=0.5,
            size_hint_y=None,
            height=dp(45)
        )
        self.video_btn.bind(on_press=lambda x: self.show_video_options())

        type_layout.add_widget(self.music_btn)
        type_layout.add_widget(self.video_btn)
        self.options_card.add_widget(type_layout)

        self.quality_scroll = MDScrollView(
            size_hint_y=None,
            height=0
        )

        self.quality_list = MDList()
        self.quality_scroll.add_widget(self.quality_list)
        self.options_card.add_widget(self.quality_scroll)

        content.add_widget(self.options_card)
        main_layout.add_widget(content)
        self.add_widget(main_layout)

    def toggle_url_section(self, instance):
        if self.url_section.height == 0:
            # Show URL section
            anim = Animation(height=dp(180), opacity=1, duration=0.3)
            anim.start(self.url_section)
            self.toggle_url_btn.text = "Hide URL Field"
        else:
            # Hide URL section
            anim = Animation(height=0, opacity=0, duration=0.3)
            anim.start(self.url_section)
            self.toggle_url_btn.text = "Show URL Field"

    def on_search_enter(self, instance):
        query = self.search_input.text.strip()

        if not query:
            self.show_dialog("Input Error", "Please enter a search query or URL")
            return

        # Check if it's a URL
        if self.is_valid_youtube_url(query):
            # It's a URL, use it directly
            self.url_input.text = query
            self.fetch_video_info(None)
        else:
            # It's a search query
            self.perform_search(query)

    def perform_search(self, query):
        self.search_btn.disabled = True
        self.search_btn.text = "SEARCHING..."
        self.progress_bar.opacity = 1
        self.progress_bar.value = 30

        # Hide other sections
        self.hide_all_sections()

        # Clear previous results
        self.results_list.clear_widgets()

        # Start search in thread
        thread = threading.Thread(target=self.search_youtube_thread, args=(query,))
        thread.daemon = True
        thread.start()

    def search_youtube_thread(self, query):
        try:
            # Using yt-dlp to search YouTube
            ydl_opts = {
                'quiet': True,
                'extract_flat': True,
                'force_json': True,
            }

            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                # Search YouTube (get top 8 results)
                search_results = ydl.extract_info(f"ytsearch8:{query}", download=False)

                if search_results and 'entries' in search_results:
                    self.search_results = search_results['entries']
                    Clock.schedule_once(lambda dt: self.display_search_results())
                else:
                    self.current_error = "No results found. Try different keywords."
                    Clock.schedule_once(self.show_error_from_thread)

        except Exception as e:
            self.current_error = f"Search failed: {str(e)}"
            Clock.schedule_once(self.show_error_from_thread)

    def display_search_results(self):
        self.results_list.clear_widgets()

        if not self.search_results:
            self.show_dialog("No Results", "No videos found for your search query.")
            return

        for result in self.search_results:
            title = result.get('title', 'Unknown Title')
            uploader = result.get('uploader', 'Unknown')
            duration = result.get('duration_string', 'N/A')
            url = result.get('url', '')

            # Clean title for display
            display_title = title[:50] + "..." if len(title) > 50 else title

            item = OneLineIconListItem(
                text=f"{display_title}\nby {uploader} • {duration}",
                on_release=lambda x, url=url: self.select_search_result(url)
            )
            item.height = dp(70)
            item.add_widget(IconLeftWidget(icon="play-circle"))
            self.results_list.add_widget(item)

        # Show results section
        anim = Animation(height=dp(300), opacity=1, duration=0.3)
        anim.start(self.results_section)

        self.search_btn.disabled = False
        self.search_btn.text = "GO"
        self.progress_bar.opacity = 0
        self.progress_bar.value = 0

    def select_search_result(self, url):
        # Fill URL field and fetch video info
        self.url_input.text = url
        self.fetch_video_info(None)

        # Hide results section
        anim = Animation(height=0, opacity=0, duration=0.3)
        anim.start(self.results_section)

    def hide_all_sections(self):
        """Hide all content sections"""
        sections = [self.results_section, self.info_card, self.options_card]
        for section in sections:
            if section.height > 0:
                anim = Animation(height=0, opacity=0, duration=0.2)
                anim.start(section)

    def go_back(self):
        self.manager.current = "welcome"

    def extract_video_id(self, url):
        """Extract video ID from YouTube URL"""
        patterns = [
            r'(?:youtube\.com\/watch\?v=|youtu\.be\/|youtube\.com\/shorts\/|youtube\.com\/embed\/)([^&\/\?]+)',
            r'youtube\.com\/watch\?.*v=([^&]+)',
            r'youtu\.be\/([^?]+)',
            r'youtube\.com\/shorts\/([^?]+)'
        ]

        for pattern in patterns:
            match = re.search(pattern, url)
            if match:
                return match.group(1)
        return None

    def is_valid_youtube_url(self, url):
        """Check if URL is a valid YouTube URL"""
        video_id = self.extract_video_id(url)
        return video_id is not None

    def fetch_video_info(self, instance):
        # Use URL from either search or URL input
        video_url = self.url_input.text.strip() if self.url_input.text.strip() else self.search_input.text.strip()

        if not video_url:
            self.show_dialog("Input Error", "Please enter a YouTube URL or search query")
            return

        if not self.is_valid_youtube_url(video_url):
            self.show_dialog("Error",
                             "Please enter a valid YouTube URL\n\nExamples:\n• https://www.youtube.com/watch?v=VIDEO_ID\n• https://youtu.be/VIDEO_ID\n• https://www.youtube.com/shorts/VIDEO_ID")
            return

        self.fetch_btn.disabled = True
        self.fetch_btn.text = "FETCHING..."
        self.progress_bar.opacity = 1
        self.progress_bar.value = 50

        # Hide results section if visible
        if self.results_section.height > 0:
            anim = Animation(height=0, opacity=0, duration=0.3)
            anim.start(self.results_section)

        self.current_video_url = video_url
        thread = threading.Thread(target=self.get_video_data_thread)
        thread.daemon = True
        thread.start()

    def get_video_data_thread(self):
        try:
            # Use yt-dlp to get video info with better error handling
            ydl_opts = {
                'quiet': True,
                'no_warnings': True,
                'socket_timeout': 30,
                'extract_flat': False,
            }

            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                # Test if URL is accessible first
                try:
                    video_info = ydl.extract_info(self.current_video_url, download=False)

                    if video_info:
                        self.video_data = video_info
                        Clock.schedule_once(lambda dt: self.display_video_info(video_info))
                    else:
                        self.current_error = "Could not fetch video information. Video might be unavailable or restricted."
                        Clock.schedule_once(self.show_error_from_thread)

                except yt_dlp.utils.DownloadError as e:
                    if "Private video" in str(e):
                        self.current_error = "This video is private and cannot be downloaded."
                    elif "Members-only" in str(e):
                        self.current_error = "This is a members-only video and cannot be downloaded."
                    elif "Video unavailable" in str(e):
                        self.current_error = "This video is unavailable in your country or has been removed."
                    else:
                        self.current_error = f"YouTube access error: {str(e)}"
                    Clock.schedule_once(self.show_error_from_thread)

                except Exception as e:
                    self.current_error = f"Error fetching video info: {str(e)}"
                    Clock.schedule_once(self.show_error_from_thread)

        except Exception as e:
            self.current_error = f"Unexpected error: {str(e)}"
            Clock.schedule_once(self.show_error_from_thread)

    def display_video_info(self, data):
        try:
            title = data.get('title', 'Unknown Title')
            uploader = data.get('uploader', 'Unknown Uploader')

            # Clean title for display
            title = title[:80] + "..." if len(title) > 80 else title

            self.video_title.text = title
            self.video_author.text = f"by {uploader}"

            # Animate the info card appearance
            anim = Animation(height=dp(120), opacity=1, duration=0.3)
            anim.start(self.info_card)

            anim2 = Animation(height=dp(350), opacity=1, duration=0.3)
            anim2.start(self.options_card)

            self.quality_list.clear_widgets()
            self.quality_scroll.height = 0

            self.fetch_btn.disabled = False
            self.fetch_btn.text = "FETCH VIDEO"
            self.progress_bar.opacity = 0
            self.progress_bar.value = 0

        except Exception as e:
            self.current_error = f"Error displaying video info: {str(e)}"
            Clock.schedule_once(self.show_error_from_thread)

    def show_error_from_thread(self, dt):
        self.show_error_safe(self.current_error)

    def show_music_options(self):
        self.quality_list.clear_widgets()

        qualities = [
            {"quality": "128k", "format": "mp3", "text": "🎵 High Quality MP3 (128 kbps)",
             "ydl_format": "bestaudio/best"},
            {"quality": "192k", "format": "mp3", "text": "🎵 Ultra Quality MP3 (192 kbps)",
             "ydl_format": "bestaudio/best"},
            {"quality": "320k", "format": "mp3", "text": "🎵 Premium Quality MP3 (320 kbps)",
             "ydl_format": "bestaudio/best"}
        ]

        for quality in qualities:
            item = OneLineIconListItem(
                text=quality["text"],
                on_release=lambda x, q=quality: self.start_download(q)
            )
            item.add_widget(IconLeftWidget(icon="music"))
            self.quality_list.add_widget(item)

        self.quality_scroll.height = dp(180)

    def show_video_options(self):
        self.quality_list.clear_widgets()

        qualities = [
            {"quality": "360p", "format": "mp4", "text": "📹 360p (Good Quality)",
             "ydl_format": "best[height<=360]/best"},
            {"quality": "480p", "format": "mp4", "text": "📹 480p (HD Ready)", "ydl_format": "best[height<=480]/best"},
            {"quality": "720p", "format": "mp4", "text": "📹 720p (HD)", "ydl_format": "best[height<=720]/best"},
            {"quality": "1080p", "format": "mp4", "text": "📹 1080p (Full HD)", "ydl_format": "best[height<=1080]/best"},
            {"quality": "best", "format": "mp4", "text": "📹 Best Available Quality", "ydl_format": "best"}
        ]

        for quality in qualities:
            item = OneLineIconListItem(
                text=quality["text"],
                on_release=lambda x, q=quality: self.start_download(q)
            )
            item.add_widget(IconLeftWidget(icon="video"))
            self.quality_list.add_widget(item)

        self.quality_scroll.height = dp(250)

    def start_download(self, quality_info):
        if not self.video_data:
            self.show_dialog("Error", "No video data available. Please fetch video info first.")
            return

        if self.downloading:
            self.show_dialog("Info", "A download is already in progress. Please wait.")
            return

        self.downloading = True
        self.progress_bar.opacity = 1
        self.progress_bar.value = 0

        title = self.video_data.get('title', 'video')
        format_type = quality_info["format"]
        quality = quality_info["quality"]
        ydl_format = quality_info["ydl_format"]

        self.show_dialog(
            "Download Started",
            f"Downloading: {title}\n\nFormat: {format_type.upper()}\nQuality: {quality}\n\nPlease wait..."
        )

        thread = threading.Thread(target=self.download_video_thread, args=(ydl_format, format_type, quality))
        thread.daemon = True
        thread.start()

    def download_video_thread(self, ydl_format, format_type, quality):
        try:
            download_path = self.get_download_path()

            # yt-dlp options with better configuration
            ydl_opts = {
                'outtmpl': os.path.join(download_path, '%(title).100s.%(ext)s'),
                'format': ydl_format,
                'progress_hooks': [self.on_progress],
                'socket_timeout': 30,
                'noprogress': True,
            }

            # For MP3, we need to add post-processing
            if format_type == 'mp3':
                ydl_opts.update({
                    'format': 'bestaudio/best',
                    'postprocessors': [{
                        'key': 'FFmpegExtractAudio',
                        'preferredcodec': 'mp3',
                        'preferredquality': quality.replace('k', ''),
                    }],
                    'writethumbnail': False,  # Disable thumbnail to avoid issues
                })

            # Create a temporary file for logging to avoid the "str object has no attribute write" error
            with tempfile.NamedTemporaryFile(mode='w+', delete=False, suffix='_yt_dlp.log') as log_file:
                ydl_opts['logger'] = self.YoutubeDLLogger(log_file.name)

                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    ydl.download([self.current_video_url])

                # Clean up log file
                try:
                    os.unlink(log_file.name)
                except:
                    pass

            Clock.schedule_once(lambda dt: self.download_complete())

        except Exception as e:
            self.current_error = f"Download failed: {str(e)}"
            Clock.schedule_once(self.show_download_error)

    class YoutubeDLLogger:
        """Custom logger to avoid the 'str object has no attribute write' error"""

        def __init__(self, log_file):
            self.log_file = log_file

        def debug(self, msg):
            pass

        def warning(self, msg):
            pass

        def error(self, msg):
            print(f"YT-DLP Error: {msg}")

    def on_progress(self, d):
        if d['status'] == 'downloading':
            if 'total_bytes' in d and d['total_bytes']:
                percentage = (d['downloaded_bytes'] / d['total_bytes']) * 100
            elif 'total_bytes_estimate' in d and d['total_bytes_estimate']:
                percentage = (d['downloaded_bytes'] / d['total_bytes_estimate']) * 100
            else:
                percentage = 0

            Clock.schedule_once(lambda dt: self.update_progress(percentage))

    def update_progress(self, percentage):
        self.progress_bar.value = percentage

    def get_download_path(self):
        """Get safe download path"""
        try:
            # For Android
            from android.storage import primary_external_storage_path
            download_path = os.path.join(primary_external_storage_path(), "Download", "ThanishaYT_Downloads")
        except:
            # For other platforms
            if hasattr(self, 'user_data_dir'):
                download_path = os.path.join(self.user_data_dir, "ThanishaYT_Downloads")
            else:
                download_path = os.path.join(os.path.expanduser("~"), "Downloads", "ThanishaYT_Downloads")

        if not os.path.exists(download_path):
            os.makedirs(download_path)
        return download_path

    def download_complete(self, dt=None):
        self.downloading = False
        self.progress_bar.opacity = 0
        self.progress_bar.value = 0

        download_path = self.get_download_path()

        if self.dialog:
            self.dialog.dismiss()

        self.show_dialog(
            "Download Complete",
            f"✅ Successfully downloaded!\n\nFile saved in:\n{download_path}"
        )

    def show_download_error(self, dt):
        self.downloading = False
        self.progress_bar.opacity = 0
        self.progress_bar.value = 0
        self.show_error_safe(self.current_error)

    def show_error_safe(self, error_msg):
        self.fetch_btn.disabled = False
        self.fetch_btn.text = "FETCH VIDEO"
        self.search_btn.disabled = False
        self.search_btn.text = "GO"
        self.progress_bar.opacity = 0
        self.progress_bar.value = 0
        self.downloading = False
        self.show_dialog("Error", error_msg)

    def show_dialog(self, title, text):
        if self.dialog:
            self.dialog.dismiss()

        self.dialog = MDDialog(
            title=title,
            text=text,
            buttons=[
                MDRaisedButton(
                    text="OK",
                    on_release=lambda x: self.dialog.dismiss()
                )
            ]
        )
        self.dialog.open()


class YouTubeDownloaderApp(MDApp):
    def build(self):
        self.theme_cls.theme_style = "Light"
        self.theme_cls.primary_palette = "Indigo"
        self.title = "Thanisha YT Downloader"

        Window.size = (400, 700)

        self.sm = MDScreenManager()
        self.sm.add_widget(WelcomeScreen())
        self.sm.add_widget(DownloadScreen())

        return self.sm


if __name__ == "__main__":
    YouTubeDownloaderApp().run()