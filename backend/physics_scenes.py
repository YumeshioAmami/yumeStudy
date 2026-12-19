"""Compact, data-driven scene frames for interactive physics illustrations."""
from math import atan2, cos, hypot, pi, radians, sin, sqrt


def _frames(duration, count, make_frame):
    return [make_frame(duration * index / (count - 1)) for index in range(count)]


def build_scene(family, model, parameters, result):
    """Build an optional animation scene from the same parameters and model result."""
    if isinstance(result, dict):
        from types import SimpleNamespace
        result = SimpleNamespace(
            readings=[SimpleNamespace(**reading) for reading in result.get("readings", [])],
            plots=[SimpleNamespace(curves=[SimpleNamespace(**curve) for curve in plot.get("curves", [])])
                   for plot in result.get("plots", [])])
    readings = {reading.label: reading.value for reading in result.readings}
    if family == "physics_forces" and model == "incline":
        duration = 2.0
        acceleration = readings["沿斜面加速度"]
        velocity = parameters.get("velocity_down_m_s", 0)
        angle = parameters["angle_deg"]
        return {"kind": "incline", "angle_deg": angle, "duration_s": duration,
                "frames": _frames(duration, 61, lambda t: {
                    "time_s": t,
                    "position_m": velocity*t + .5*acceleration*t*t,
                    "velocity_m_s": velocity + acceleration*t,
                }), "readout": "沿斜面位移", "unit": "m"}
    if family == "physics_forces" and model == "spring_force":
        deformation=parameters["deformation_m"]
        return {"kind": "spring", "duration_s": 1,
                "label": "缓慢拉伸到设定形变量", "frames": _frames(1, 41, lambda t: {
                    "time_s": t, "displacement_m": deformation*t})}
    if family == "physics_forces" and model == "pulley":
        duration=2
        acceleration=readings["B 的向下加速度"]
        return {"kind": "pulley", "duration_s": duration, "frames": _frames(duration,61,lambda t: {
            "time_s":t, "displacement_m":.5*acceleration*t*t})}
    if family == "physics_forces" and model == "elevator":
        return {"kind": "elevator", "duration_s": 2, "acceleration_m_s2":parameters["acceleration_up_m_s2"],
                "frames":_frames(2,41,lambda t:{"time_s":t,"position_m":.5*parameters["acceleration_up_m_s2"]*(t-1)**2})}
    if family == "physics_oscillation" and model == "oscillator":
        points = result.plots[0].curves[0].points
        return {"kind": "spring", "duration_s": points[-1][0], "frames": [
            {"time_s": t, "displacement_m": x} for t, x in points]}
    if family == "physics_oscillation" and model == "pendulum" and "length_m" in parameters:
        times = [point[0] for point in result.plots[0].curves[0].points]
        points = result.plots[1].curves[0].points
        return {"kind": "pendulum", "length_m": parameters["length_m"],
                "duration_s": result.plots[0].curves[0].points[-1][0], "frames": [
                    {"time_s": t, "angle_rad": atan2(x, -y)}
                    for t, (x, y) in zip(times, points)]}
    if family == "physics_orbits" and model == "circular":
        duration = parameters.get("duration_s") or 2*pi/parameters["angular_speed_rad_s"]
        r, w = parameters["radius_m"], parameters["angular_speed_rad_s"]
        return {"kind": "orbit", "duration_s": duration, "frames": _frames(duration, 81, lambda t: {
            "time_s": t, "x_m": r*sin(w*t), "y_m": -r*cos(w*t)})}
    if family == "physics_orbits" and model == "orbit":
        a, e = parameters["semimajor_axis_m"], parameters["eccentricity"]
        mu = 6.67430e-11 * parameters["central_mass_kg"]
        duration = 2*pi*sqrt(a**3/mu)
        b = a*sqrt(1-e*e)
        frames = []
        for t in [duration*i/100 for i in range(101)]:
            mean_anomaly = 2*pi*t/duration
            eccentric = mean_anomaly
            for _ in range(8):
                eccentric -= (eccentric-e*sin(eccentric)-mean_anomaly)/(1-e*cos(eccentric))
            frames.append({"time_s": t, "x_m": a*(cos(eccentric)-e), "y_m": b*sin(eccentric)})
        return {"kind": "orbit", "duration_s": duration, "frames": frames}
    if family == "physics_momentum" and model == "collision":
        velocity_a = parameters["velocity_a_m_s"]
        velocity_b = parameters["velocity_b_m_s"]
        post_a = [readings["A 末速度 x"], readings["A 末速度 y"]]
        post_b = [readings["B 末速度 x"], readings["B 末速度 y"]]
        return {"kind": "collision", "duration_s": 2, "collision_time_s": 1,
                "frames": _frames(2, 61, lambda t: {
                    "time_s": t,
                    "a_x": -.45*parameters["normal"][0]/hypot(*parameters["normal"]) +
                           (velocity_a[0] if t < 1 else post_a[0])*(t-1),
                    "a_y": -.45*parameters["normal"][1]/hypot(*parameters["normal"]) +
                           (velocity_a[1] if t < 1 else post_a[1])*(t-1),
                    "b_x": .45*parameters["normal"][0]/hypot(*parameters["normal"]) +
                           (velocity_b[0] if t < 1 else post_b[0])*(t-1),
                    "b_y": .45*parameters["normal"][1]/hypot(*parameters["normal"]) +
                           (velocity_b[1] if t < 1 else post_b[1])*(t-1),
                    "phase": "碰前" if t < 1 else "碰后"})}
    if family == "physics_mechanical_waves" and model == "waves":
        p = parameters
        return {"kind": "wave", "duration_s": max(1/p["frequency_hz"], .1),
                "amplitude_m": p["amplitude_m"], "wavelength_m": p["wavelength_m"],
                "frequency_hz": p["frequency_hz"], "x_end_m": p["x_end_m"],
                "reflected_ratio": p.get("reflected_ratio", 0), "phase_deg": p.get("phase_deg", 0),
                "second_amplitude_m": p.get("second_amplitude_m", 0),
                "second_phase_deg": p.get("second_phase_deg", 0),
                "frames": _frames(max(1/p["frequency_hz"], .1), 61, lambda t: {"time_s": t})}
    if family == "physics_ray_optics" and model == "imaging":
        curve = next((curve for plot in result.plots for curve in plot.curves if len(curve.points) > 2), None)
        if curve:
            return {"kind": "rays", "duration_s": 3, "tracks": [
                {"name": curve.label, "points": curve.points}]}
    if family == "physics_magnetic" and model == "particle":
        points = result.plots[0].curves[0].points
        return {"kind": "path", "duration_s": parameters["duration_s"], "frames": [
            {"time_s": t, "x_m": x, "y_m": y} for t, (x, y) in enumerate(points)]}
    if family == "physics_experiments" and model == "projectile":
        curve = next((curve for plot in result.plots for curve in plot.curves
                      if "轨迹" in curve.label and len(curve.points) > 1), None)
        if curve:
            times = parameters["times_s"]
            return {"kind": "path", "duration_s": times[-1], "frames": [
                {"time_s": t, "x_m": x, "y_m": y}
                for t, (x, y) in zip(times, curve.points)]}
    return None
