# Saved maps

Maps saved with slam_toolbox, one `<name>.pgm` and `<name>.yaml` pair each.
Keep each `.pgm` under 1 MB (a pre-commit hook rejects bigger files).

With `slam.launch.py` running and the map looking complete in RViz:

```bash
ros2 run nav2_map_server map_saver_cli -f src/rover_navigation/maps/<name>
```

Name sim maps after their world (`rover_room_sim`) and real ones after the
room and date.
