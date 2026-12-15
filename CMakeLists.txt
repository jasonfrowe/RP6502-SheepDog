cmake_minimum_required(VERSION 3.28)

include(${CMAKE_CURRENT_LIST_DIR}/tools/rp6502.cmake)

project(RP6502_SheepDog C CXX ASM)

find_package(Python3 REQUIRED COMPONENTS Interpreter)
set(ART_PYTHON ${Python3_EXECUTABLE})

add_executable(RP6502_SheepDog)
rp6502_align(RP6502_SheepDog "XRAM_(?!IMG_|TILES_|MAP_|KEYBOARD|GAMEPAD|PSG).*")

function(sheep_sheet name w h xram_dest)
    set(out ${CMAKE_CURRENT_BINARY_DIR}/${name}.bin)
    add_custom_command(
        OUTPUT ${out}
        COMMAND ${ART_PYTHON} ${CMAKE_CURRENT_SOURCE_DIR}/tools/png2bin.py
            ${CMAKE_CURRENT_SOURCE_DIR}/images/${name}.png ${out} ${w} ${h} 4
        DEPENDS ${CMAKE_CURRENT_SOURCE_DIR}/tools/png2bin.py ${CMAKE_CURRENT_SOURCE_DIR}/images/${name}.png
        VERBATIM
    )
    rp6502_asset(RP6502_SheepDog XRAM(${xram_dest}) ${out})
endfunction()

# 4bpp Tilesets & Sprite Sheets (100% custom Mode 2 + Mode 5 art, ZERO Mode 1!)
sheep_sheet(tiles_field  8  8 XRAM_TILES_FIELD)
sheep_sheet(tiles_ui     8  8 XRAM_TILES_UI)
sheep_sheet(sheep       12 12 XRAM_IMG_SHEEP)
sheep_sheet(dog         16 12 XRAM_IMG_DOG)
sheep_sheet(wolf        16 12 XRAM_IMG_WOLF)
sheep_sheet(crow        12 12 XRAM_IMG_CROW)
sheep_sheet(hiker       12 16 XRAM_IMG_HIKER)
sheep_sheet(fx          12 12 XRAM_IMG_FX)

# 16-color palettes loaded directly into XRAM
rp6502_asset(RP6502_SheepDog XRAM(XRAM_PALETTES) images/palettes.bin)

# Streamed 7-channel OPL2 VGM Music Tracks (unique track per stage!)
foreach(track Title Field Hills Highlands Chaos Won Over)
    rp6502_asset(RP6502_SheepDog ${track}.vgm music/${track}.vgm)
endforeach()

# Streamed 11,025 Hz 8-bit PCM farm vocalizations (bark, bleats, wolf, crow, hiker, gate)
rp6502_asset(RP6502_SheepDog pcm.bin music/pcm.bin)

rp6502_executable(RP6502_SheepDog DATA default RESET default)
rp6502_web(RP6502_SheepDog)

target_include_directories(RP6502_SheepDog PRIVATE src)
target_compile_options(RP6502_SheepDog PRIVATE -Oz -fno-unroll-loops -Wall -Wextra)
target_link_options(RP6502_SheepDog PRIVATE -Oz -Wl,-mllvm,-inline-threshold=0)

target_sources(RP6502_SheepDog PRIVATE
    src/main.c
    src/flock.c
    src/input.c
    src/math_fixed.c
    src/music.c
    src/opl.c
    src/pcm.c
    src/psg.c
    src/save.c
    src/vgm.c
    src/video.c
)
