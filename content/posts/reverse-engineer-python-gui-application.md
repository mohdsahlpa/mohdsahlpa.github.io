---
title: "how much python can i get back from an exe?"
date: 2025-06-30T19:57:16+05:30
lastmod: 2026-12-25T16:03:36+05:30
author: "mohdsahlpa"
description: "I unpacked a PyInstaller app and followed a webcam frame from OpenCV to a Tkinter window. The decompiler had its own ideas about how Python works."
summary: "1,008 files in a PyInstaller archive. I was interested in one of them."
series: ["security research"]
tags: ["reverse engineering", "pyinstaller", "python", "security"]
---

Somewhere in the middle of the Python file I got back was this gem.

```python
if None.streaming:
```

I'd love to know what `None` was streaming.

I had a Windows GUI application, `app.exe`, and I wanted to see what the person who wrote it had done in Python. By this point I had a file called `app.py`, complete with imports, a class and even the font size they'd picked for the buttons. Apparently the loop that kept the whole thing running was asking a bit too much.

## backing up a little

All I had to start with was the exe. Here's what I could tell about it without opening the app.

```console
$ file app.exe
app.exe: PE32+ executable (GUI) x86-64, for MS Windows, 7 sections

$ strings app.exe | grep pyinstaller
_pyinstaller_pyz
```

The first command told me it was a 64-bit Windows GUI app. The second gave me something to work with.

When you bundle a Python app with PyInstaller, the machine you send it to doesn't need a separate Python install. Well, the interpreter has to come from somewhere. In this case I found `python310.dll` sitting in the bundle along with the libraries the app used and the part I was after, the application's own Python bytecode.

## 1,008 files. i needed one.

I ran [pyinstxtractor](https://github.com/extremecoders-re/pyinstxtractor) against the exe. I've trimmed the output here.

```console
$ python3 pyinstxtractor.py app.exe
[+] Python version: 3.10
[+] Length of package: 59743120 bytes
[+] Found 1008 files in CArchive
[+] Possible entry point: pyiboot01_bootstrap.pyc
[+] Possible entry point: pyi_rth__tkinter.pyc
[+] Possible entry point: exe.pyc
[!] Skipping pyz extraction
[+] Successfully extracted pyinstaller archive: app.exe
```

That last line looks a lot better if you skip the one above it.

I was running the extractor with a different version of Python from the one used to build the app. It unpacked the outer archive into `app.exe_extracted/` but skipped the inner `PYZ` archive. If I needed a module from there, I'd run the extractor again with Python 3.10. Luckily the entry script was already in the outer archive.

The extractor also had a fairly generous definition of *possible entry point*. The bootstrap gets the bundled Python environment going. The Tkinter runtime hook sets things up for Tkinter. I wanted the bit that ran after all that.

One annoying detail in my notes. The extractor log says `exe.pyc`, while the directory listing and the decompiler header both say `app.pyc`. I've used the filename from the directory listing below. If you're following along with your own app, check what actually landed in the folder.

```sh
pycdc ./app.exe_extracted/app.pyc > app.py
```

That `> app.py` is doing a lot for my confidence here. Whatever [pycdc](https://github.com/zrax/pycdc) prints goes into a file with a nice little Python icon.

## so what was it streaming?

The buttons said `Start Streaming` and `Stop Streaming`. I was more interested in where the video went once you clicked start.

```python
self.cap = cv2.VideoCapture(0)
```

Camera index zero. On a laptop that's usually the webcam. A little further down I found these lines.

```python
(ret, frame) = self.cap.read()
```

```python
frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
img = Image.fromarray(frame_rgb)
```

OpenCV reads a frame with the colour channels in blue, green, red order. Pillow expects red, green, blue here. Skip that conversion and you get to see what you'd look like with the red and blue swapped.

From there the code created an `ImageTk.PhotoImage` and updated a Tkinter label. There's a small detail in there I quite like.

```python
self.video_label.imgtk = imgtk
```

Why bother sticking the image onto the label as an attribute when you're about to tell the label to display it anyway? It keeps a Python reference to the image. Otherwise you can end up with a perfectly good window, two working buttons and a blank space where your face should be.

So I could follow a frame all the way from the webcam to a label in the same window. That's as far as the word *streaming* took me in the code I recovered. I didn't see anything in that path sending frames over the network.

## how much of app.py did i actually get back?

Here's another line straight out of the file.

```python
button_frame.pack(10, **('pady',))
```

Python expects a mapping after `**`. That's a tuple. Between the value `10` and the name `pady`, I'd be fairly comfortable writing that one back out by hand.

```python
button_frame.pack(pady=10)
```

Now take the line at the top of this post. The start button sets `self.streaming` to `True` and kicks off a thread. The stop button sets it to `False`. Somewhere in between, the app has to keep reading frames. My first guess would be `while self.streaming:`.

Would I put that in a version I was rebuilding? Yeah. Would I quote it as the exact line the developer wrote? I'd want to check the jumps in the bytecode first.

I went into this wondering how much of a Python app I could get back from a single exe. Turns out I can tell you the buttons used Arial, size 12. I'm still guessing how the loop was written.
