import subprocess
import os

def convert_to_web_format(input_path):
    """
    Convert video to web-compatible H.264 MP4 format using FFmpeg.
    Returns path to converted file, or original if conversion fails.
    """
    # Create output path
    base, ext = os.path.splitext(input_path)
    output_path = f"{base}_web.mp4"
    
    try:
        # Check if ffmpeg is available
        subprocess.run(['ffmpeg', '-version'], 
                      stdout=subprocess.DEVNULL, 
                      stderr=subprocess.DEVNULL, 
                      check=True)
    except (subprocess.CalledProcessError, FileNotFoundError):
        print("⚠️ FFmpeg not found, skipping conversion")
        return input_path
    
    try:
        print(f"🔄 Converting video to web format: {input_path}")
        
        # FFmpeg command for web-compatible video
        cmd = [
            'ffmpeg',
            '-i', input_path,           # Input file
            '-c:v', 'libx264',          # H.264 video codec
            '-preset', 'fast',          # Encoding speed
            '-crf', '23',               # Quality (lower = better, 23 is good)
            '-pix_fmt', 'yuv420p',      # Pixel format for compatibility
            '-movflags', '+faststart',  # Enable streaming
            '-y',                       # Overwrite output
            output_path
        ]
        
        result = subprocess.run(
            cmd,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
            timeout=60
        )
        
        if result.returncode == 0 and os.path.exists(output_path):
            # Conversion successful - delete original
            try:
                os.remove(input_path)
                print(f"✅ Converted to web format: {output_path}")
                return output_path
            except:
                pass
            return output_path
        else:
            print(f"⚠️ Conversion failed, using original")
            return input_path
            
    except subprocess.TimeoutExpired:
        print("⚠️ Conversion timeout, using original")
        return input_path
    except Exception as e:
        print(f"⚠️ Conversion error: {e}")
        return input_path


def is_web_compatible(video_path):
    """
    Check if video is already web-compatible using ffprobe.
    """
    try:
        cmd = [
            'ffprobe',
            '-v', 'error',
            '-select_streams', 'v:0',
            '-show_entries', 'stream=codec_name',
            '-of', 'default=noprint_wrappers=1:nokey=1',
            video_path
        ]
        
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
        codec = result.stdout.strip()
        
        # H.264 codec is web-compatible
        return codec in ['h264', 'avc1', 'libx264']
        
    except:
        return False