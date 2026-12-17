"""Analytic two-bone inverse kinematics for 2D character rigs."""
from __future__ import annotations
from dataclasses import dataclass
from math import acos, atan2, cos, sin, sqrt, pi, isfinite
from ..geometry import Vec2
from .timeline import Pose


@dataclass(frozen=True)
class IKSolution:
    root_rotation: float
    child_rotation: float
    joint: Vec2
    end: Vec2
    reachable: bool


def solve_two_bone_ik(root: Vec2, target: Vec2, upper_length: float,
                      lower_length: float, bend_direction: int = 1) -> IKSolution:
    """Solve a planar two-segment chain in world coordinates.

    Rotations are absolute for the root segment and relative for the child.
    bend_direction must be +1 or -1 and selects the elbow/knee side.
    """
    if (not all(isfinite(v) for v in (root.x,root.y,target.x,target.y,
                                       upper_length,lower_length))
        or upper_length <= 0 or lower_length <= 0):
        raise ValueError("IK inputs must be finite and segment lengths positive")
    if bend_direction not in (-1,1):
        raise ValueError("bend_direction must be -1 or +1")
    dx,dy=target.x-root.x,target.y-root.y
    distance=sqrt(dx*dx+dy*dy)
    if distance < 1e-9:
        base_angle=0.0
        distance=1e-9
    else:
        base_angle=atan2(dy,dx)
    minimum=abs(upper_length-lower_length)+1e-8
    maximum=upper_length+lower_length-1e-8
    reachable=minimum <= distance <= maximum
    solved_distance=max(minimum,min(maximum,distance))
    cos_root=max(-1.0,min(1.0,(upper_length**2+solved_distance**2-lower_length**2)/
                              (2*upper_length*solved_distance)))
    root_offset=acos(cos_root)
    root_rotation=base_angle-bend_direction*root_offset
    cos_internal=max(-1.0,min(1.0,(upper_length**2+lower_length**2-solved_distance**2)/
                                 (2*upper_length*lower_length)))
    child_rotation=bend_direction*(pi-acos(cos_internal))
    joint=Vec2(root.x+cos(root_rotation)*upper_length,
               root.y+sin(root_rotation)*upper_length)
    end=Vec2(joint.x+cos(root_rotation+child_rotation)*lower_length,
             joint.y+sin(root_rotation+child_rotation)*lower_length)
    return IKSolution(root_rotation,child_rotation,joint,end,reachable)


def ik_poses(root_bone_id: str, child_bone_id: str, solution: IKSolution) -> dict[str, Pose]:
    if not root_bone_id or not child_bone_id or root_bone_id == child_bone_id:
        raise ValueError("IK requires two distinct bone IDs")
    return {root_bone_id:Pose(rotation=solution.root_rotation),
            child_bone_id:Pose(rotation=solution.child_rotation)}
